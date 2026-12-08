"""Black-box acceptance tests for task I3 (issue #19, docs/desenho/I3.md).

Only the CLI, its stdout/stderr/exit code and the files the design names as
outputs (`<reports-dir>/<thread>.md`, `<reports-dir>/<thread>.jsonl` and the
existence of `<checkpoint-dir>/checkpoints.db`) are used. No network: the
provider is `fake://` or, for tokens, an `openai://` stub on 127.0.0.1 served
by this test.

Most of the behaviour these items describe was already present on `main`
when the tests were written (probed from outside on 2026-12-08); those tests
are not marked pending and guard the contract the PA consumes. The one gap
found (tokens reported by the provider never reach the telemetry) is marked
`pending` = xfail(strict=True, raises=AssertionError): the dev removes the
mark in the I3 PR.
"""

from __future__ import annotations

import json
import os
import subprocess
import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent
FIXTURES_DIR = Path(__file__).parent / "acceptance_data"
NODES = ("reviewer", "security", "adversarial")

# New-file lines 1..3 are added; line 2 is `second_line = 2`.
DIFF = """diff --git a/src/x.py b/src/x.py
index 1..2 100644
--- a/src/x.py
+++ b/src/x.py
@@ -1,1 +1,4 @@
+first_line = 1
+second_line = 2
+third_line = 3
 x = 0
"""

pending = pytest.mark.xfail(strict=True, raises=AssertionError, reason="pendente: tarefa I3 (#19)")

MIXED = FIXTURES_DIR / "fake_model_i3_mixed.json"
TWO_INVALID = FIXTURES_DIR / "fake_model_two_invalid.json"


def cli(args: list[str], env: dict[str, str] | None = None) -> subprocess.CompletedProcess:
    run_env = os.environ.copy()
    for var in ("REVIEW_API_KEY", "REVIEW_BASE_URL", "REVIEW_MODEL"):
        run_env.pop(var, None)
    run_env.update(env or {})
    return subprocess.run(
        ["uv", "run", "python", "src/review_graph/cli.py", *args],
        capture_output=True,
        text=True,
        cwd=ROOT,
        env=run_env,
        check=False,
        timeout=120,
    )


class Workspace:
    """Per-test diff, checkpoint dir and reports dir, as the PA would lay them out."""

    def __init__(self, tmp_path: Path) -> None:
        self.diff = tmp_path / "pr.diff"
        self.diff.write_text(DIFF)
        self.ckpt = tmp_path / "checkpoints"
        self.reports = tmp_path / "reports"
        self.ckpt.mkdir()
        self.reports.mkdir()

    def dirs(self) -> list[str]:
        return ["--checkpoint-dir", str(self.ckpt), "--reports-dir", str(self.reports)]

    def run(self, thread: str, model: str, env: dict | None = None) -> subprocess.CompletedProcess:
        return cli(["run", str(self.diff), "--thread", thread, *self.dirs(), "--model", model], env)

    def resume(
        self, thread: str, flag: str, model: str, env: dict | None = None
    ) -> subprocess.CompletedProcess:
        return cli(["resume", thread, flag, *self.dirs(), "--model", model], env)

    def stats(self, thread: str) -> subprocess.CompletedProcess:
        return cli(["stats", thread, *self.dirs()])


def fake(path: Path) -> str:
    return f"fake://{path}"


def ok(result: subprocess.CompletedProcess, what: str) -> None:
    assert result.returncode == 0, (
        f"{what} failed ({result.returncode}):\n{result.stdout}\n{result.stderr}"
    )


def table_rows(stdout: str) -> list[list[str]]:
    """Rows of the stats table (tab-separated, empty cells kept)."""
    return [line.split("\t") for line in stdout.splitlines() if line.split("\t")[0] in NODES]


@pytest.fixture
def ws(tmp_path: Path) -> Workspace:
    return Workspace(tmp_path)


# ------------------------------------------------------------ openai stub


class _Stub(BaseHTTPRequestHandler):
    """Minimal OpenAI-compatible chat endpoint that reports token usage."""

    TOKENS = 4242

    def do_POST(self) -> None:  # noqa: N802 (http.server API)
        length = int(self.headers.get("Content-Length", 0))
        self.rfile.read(length)
        content = json.dumps({"findings": [], "decision": "continue"})
        body = json.dumps(
            {
                "id": "qa-i3",
                "object": "chat.completion",
                "model": "qa-stub",
                "choices": [
                    {
                        "index": 0,
                        "message": {"role": "assistant", "content": content},
                        "finish_reason": "stop",
                    }
                ],
                "usage": {
                    "prompt_tokens": 4000,
                    "completion_tokens": 242,
                    "total_tokens": self.TOKENS,
                },
            }
        ).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args: object) -> None:  # noqa: A002
        pass


@pytest.fixture
def openai_stub() -> Iterator[dict[str, str]]:
    server = ThreadingHTTPServer(("127.0.0.1", 0), _Stub)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield {
            "REVIEW_BASE_URL": f"http://127.0.0.1:{server.server_address[1]}/v1",
            "REVIEW_API_KEY": "qa-i3-dummy-key",
            "REVIEW_MODEL": "qa-stub",
        }
    finally:
        server.shutdown()
        server.server_close()


# ------------------------------------------------------------------ tests


class TestI3Integration:
    def test_A_I3_1_pr_sha_thread_end_to_end(self, ws: Workspace):
        """A-I3-1: run with thread pr4-a1b2c3d4 and a fake model pauses at the gate,
        writes the checkpoint and can be continued with resume --approve."""
        thread = "pr4-a1b2c3d4"
        res = ws.run(thread, fake(MIXED))
        ok(res, "run")
        assert f"paused at human_gate: thread {thread}" in res.stdout, res.stdout
        assert (ws.ckpt / "checkpoints.db").is_file(), list(ws.ckpt.iterdir())
        ok(ws.resume(thread, "--approve", fake(MIXED)), "resume --approve")

    def test_A_I3_2_approve_writes_grounded_report(self, ws: Workspace):
        """A-I3-2: resume --approve on a paused thread writes <thread>.md in the
        reports dir, starting with '# Code Review Report' and holding the grounded
        finding (evidence that exists in the diff)."""
        thread = "pr4-a1b2c3d4"
        res = ws.run(thread, fake(MIXED))
        ok(res, "run")
        assert "reviewer: ok attempts=1 kept=1" in res.stdout, res.stdout
        ok(ws.resume(thread, "--approve", fake(MIXED)), "resume --approve")
        report = ws.reports / f"{thread}.md"
        assert report.is_file(), list(ws.reports.iterdir())
        text = report.read_text()
        assert text.startswith("# Code Review Report"), text[:200]
        assert "QA-I3 grounded claim on second line" in text, text
        assert "src/x.py:2" in text and "second_line = 2" in text, text

    def test_A_I3_3_reject_writes_no_report(self, ws: Workspace):
        """A-I3-3: resume --reject on a paused thread exits 0 and writes no <thread>.md."""
        thread = "pr5-deadbeef"
        ok(ws.run(thread, fake(MIXED)), "run")
        res = ws.resume(thread, "--reject", fake(MIXED))
        assert res.returncode == 0, f"{res.returncode}\n{res.stdout}\n{res.stderr}"
        assert not (ws.reports / f"{thread}.md").exists(), list(ws.reports.iterdir())

    def test_A_I3_4_stats_attempts_latency_result(self, ws: Workspace):
        """A-I3-4 (fake provider): stats shows the header and one row per node, in
        order, with attempts, latency and the correct result; tokens stay empty
        because the fake provider supplies none."""
        thread = "pr6-cafef00d"
        ok(ws.run(thread, fake(MIXED)), "run")
        res = ws.stats(thread)
        ok(res, "stats")
        lines = res.stdout.splitlines()
        assert lines and lines[0] == "node\tattempts\tlatency_ms\ttokens\tresult", res.stdout
        rows = table_rows(res.stdout)
        assert [r[0] for r in rows] == list(NODES), res.stdout
        by_node = {r[0]: r for r in rows}
        assert all(len(r) == 5 for r in rows), rows
        assert by_node["reviewer"][1] == "1" and by_node["reviewer"][4] == "ok", rows
        assert by_node["security"][1] == "2" and by_node["security"][4] == "inconclusive", rows
        assert by_node["adversarial"][4] == "ok", rows
        for r in rows:
            assert r[2].isdigit(), f"latency_ms not an integer: {r}"
            assert r[3] == "", f"tokens must be empty without provider usage: {r}"

    @pending
    def test_A_I3_4_stats_tokens_when_provider_reports_them(
        self, ws: Workspace, openai_stub: dict[str, str]
    ):
        """A-I3-4 (provider with usage): with an OpenAI-compatible provider that
        returns usage, stats shows the tokens per node and result ok."""
        thread = "pr6-0b0e0c0d"
        ok(ws.run(thread, "openai://qa-stub", env=openai_stub), "run")
        res = ws.stats(thread)
        ok(res, "stats")
        rows = table_rows(res.stdout)
        assert [r[0] for r in rows] == list(NODES), res.stdout
        for r in rows:
            assert r[3] == str(_Stub.TOKENS), f"tokens not reported: {r}"
            assert r[4] == "ok", r

    def test_A_I3_5_inconclusive_comes_from_nodes_not_thread(self, ws: Workspace):
        """A-I3-5: thread pr4-test with every node answering invalid output prints
        'reviewer: inconclusive attempts=2'; the word 'inconclusive' comes from the
        node result, never from the thread id."""
        thread = "pr4-test"
        res = ws.run(thread, fake(TWO_INVALID))
        ok(res, "run")
        assert "reviewer: inconclusive attempts=2" in res.stdout, res.stdout
        assert f"paused at human_gate: thread {thread}" in res.stdout, res.stdout
        events = [
            json.loads(line)
            for line in (ws.reports / f"{thread}.jsonl").read_text().splitlines()
            if line.strip()
        ]
        assert events, "telemetry is empty"
        assert {e["thread_id"] for e in events} == {thread}, events
        assert "inconclusive" not in thread
        assert any(e["result"] == "inconclusive" for e in events), events

    def test_A_I3_6_report_lists_node_status(self, ws: Workspace):
        """A-I3-6: with some nodes inconclusive, resume --approve writes a report with
        '## Node status' listing every node with its status and attempts."""
        thread = "pr8-12345678"
        ok(ws.run(thread, fake(MIXED)), "run")
        ok(ws.resume(thread, "--approve", fake(MIXED)), "resume --approve")
        text = (ws.reports / f"{thread}.md").read_text()
        assert "## Node status" in text, text
        section = text.split("## Node status", 1)[1]
        assert "reviewer: ok (attempts: 1)" in section, section
        assert "security: inconclusive (attempts: 2)" in section, section
        assert "adversarial: ok (attempts: 1)" in section, section
