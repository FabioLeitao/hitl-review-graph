"""Black-box acceptance tests for task I3 (issue #19, docs/desenho/I3.md, revised in c40e88d).

Only the CLI, its stdout/stderr/exit code and the files the design names as
outputs (`<reports-dir>/<thread>.md`, `<reports-dir>/<thread>.jsonl`, the
existence of `<checkpoint-dir>/checkpoints.db` and the two READMEs) are used.
No network: the provider is `fake://` or, for tokens, an `openai://` stub on
127.0.0.1 served by this test (with NO_PROXY set).

Items marked [guarda] in the design already hold on `main` and enter without a
mark, as guards of the contract (ADR-008). Items marked [novo] are `pending` =
xfail(strict=True, raises=AssertionError): the dev removes the mark in the I3 PR.
In pending tests, preparation steps that already work on `main` fail with
`pytest.fail` (via `prep`), never with AssertionError, so a broken setup is a
hard failure and not an "expected failure" (docs/arquitetura.md).
"""

from __future__ import annotations

import json
import os
import re
import shlex
import subprocess
import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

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

# examples/vulnerable.diff: new-file line 14 = secret, 16 = f-string, 17 = return.
VULNERABLE_DIFF = ROOT / "examples" / "vulnerable.diff"
SECRET = "sk-12345-hardcoded-secret"
# The fabricated evidence of fake_model_i3_out_of_tolerance.json (security node).
FABRICATED_EVIDENCE = "this exact string does not exist in the diff"

pending = pytest.mark.xfail(strict=True, raises=AssertionError, reason="pendente: tarefa I3 (#19)")

MIXED = FIXTURES_DIR / "fake_model_i3_mixed.json"
TWO_INVALID = FIXTURES_DIR / "fake_model_two_invalid.json"
OFF_BY_ONE = FIXTURES_DIR / "fake_model_real_round_off_by_one.json"
OUT_OF_TOLERANCE = FIXTURES_DIR / "fake_model_i3_out_of_tolerance.json"
QUICKSTART_FIXTURE = ROOT / "examples" / "fake_model_quickstart.json"

# The quickstart block of the design, item 8, literally.
QS_RUN = (
    "uv run review run examples/vulnerable.diff --thread demo1"
    " --model fake://examples/fake_model_quickstart.json"
)
QS_RESUME = (
    "uv run review resume demo1 --approve --model fake://examples/fake_model_quickstart.json"
)

README_LITERALS = (
    "pr<n>-<sha8>",
    "--by",
    "--sha",
    "schema",
    "human_decision",
    "file_not_in_diff",
    "evidence_too_short",
    "evidence_not_in_diff",
    "line_out_of_tolerance",
    "ambiguous_anchor",
    "already exists",
    "is not waiting at human_gate",
)
DESERIALIZATION_WARNINGS = ("Deserializing unregistered type", "Blocked deserialization")
TS_RE = re.compile(r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")
SHA40 = "0123456789abcdef0123456789abcdef01234567"


def _env(env: dict[str, str] | None) -> dict[str, str]:
    run_env = os.environ.copy()
    for var in ("REVIEW_API_KEY", "REVIEW_BASE_URL", "REVIEW_MODEL", "LANGGRAPH_STRICT_MSGPACK"):
        run_env.pop(var, None)
    run_env.update(env or {})
    return run_env


def _exec(argv: list[str], env: dict[str, str] | None) -> subprocess.CompletedProcess:
    return subprocess.run(
        argv,
        capture_output=True,
        text=True,
        cwd=ROOT,
        env=_env(env),
        check=False,
        timeout=120,
    )


def cli(args: list[str], env: dict[str, str] | None = None) -> subprocess.CompletedProcess:
    return _exec(["uv", "run", "python", "src/review_graph/cli.py", *args], env)


def review(args: list[str], env: dict[str, str] | None = None) -> subprocess.CompletedProcess:
    """The installed `review` entry point, as the README and the PA call it."""
    return _exec(["uv", "run", "review", *args], env)


def ok(result: subprocess.CompletedProcess, what: str) -> None:
    """Assertion for guard tests (no pending mark)."""
    assert result.returncode == 0, (
        f"{what} failed ({result.returncode}):\n{result.stdout}\n{result.stderr}"
    )


def prep(result: subprocess.CompletedProcess, what: str) -> None:
    """Preparation step of a pending test: a failure here is never an expected failure."""
    if result.returncode != 0:
        pytest.fail(
            f"preparation step {what} failed ({result.returncode}):\n{result.stdout}\n{result.stderr}"
        )


class Workspace:
    """Per-test diff, checkpoint dir and reports dir, as the PA would lay them out."""

    def __init__(self, base: Path) -> None:
        base.mkdir(parents=True, exist_ok=True)
        self.diff = base / "pr.diff"
        self.diff.write_text(DIFF)
        self.ckpt = base / "checkpoints"
        self.reports = base / "reports"
        self.ckpt.mkdir()
        self.reports.mkdir()

    def dirs(self) -> list[str]:
        return ["--checkpoint-dir", str(self.ckpt), "--reports-dir", str(self.reports)]

    def run(
        self,
        thread: str,
        model: str,
        env: dict[str, str] | None = None,
        diff: Path | None = None,
    ) -> subprocess.CompletedProcess:
        target = str(diff or self.diff)
        return cli(["run", target, "--thread", thread, *self.dirs(), "--model", model], env)

    def resume(
        self,
        thread: str,
        flag: str,
        model: str,
        env: dict[str, str] | None = None,
        extra: list[str] | None = None,
    ) -> subprocess.CompletedProcess:
        args = ["resume", thread, flag, *(extra or []), *self.dirs(), "--model", model]
        return cli(args, env)

    def stats(self, thread: str) -> subprocess.CompletedProcess:
        return cli(["stats", thread, *self.dirs()])

    def quickstart(
        self, line: str, env: dict[str, str] | None = None
    ) -> subprocess.CompletedProcess:
        """Run one README quickstart line, adding only this workspace's dirs."""
        argv = shlex.split(line)
        assert argv[:3] == ["uv", "run", "review"], argv
        return review([*argv[3:], *self.dirs()], env)

    def jsonl(self, thread: str) -> Path:
        return self.reports / f"{thread}.jsonl"

    def events(self, thread: str) -> list[dict[str, Any]]:
        path = self.jsonl(thread)
        if not path.is_file():
            pytest.fail(f"telemetry {path.name} missing: {list(self.reports.iterdir())}")
        return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]

    def node_events(self, thread: str) -> list[dict[str, Any]]:
        """Node events; lines without `event` (before schema 1) count as node events."""
        return [e for e in self.events(thread) if e.get("event", "node") == "node"]

    def report(self, thread: str) -> str:
        path = self.reports / f"{thread}.md"
        if not path.is_file():
            pytest.fail(f"report {path.name} missing: {list(self.reports.iterdir())}")
        return path.read_text()


def fake(path: Path) -> str:
    return f"fake://{path}"


STATS_HEADER = "node\tattempts\tlatency_ms\ttokens\tresult"


def table_rows(stdout: str) -> list[list[str]]:
    """Every stats line after the header, unfiltered (tab-separated, empty cells kept)."""
    return [line.split("\t") for line in stdout.splitlines()[1:]]


def assert_stats_three_node_rows(stdout: str) -> None:
    """A-I3-10: the whole stats stdout is the header plus exactly the three node rows."""
    lines = stdout.splitlines()
    assert lines and lines[0] == STATS_HEADER, stdout
    assert [r[0] for r in table_rows(stdout)] == list(NODES), stdout
    assert "human_gate" not in stdout, stdout


def report_findings(text: str) -> list[str]:
    return [line for line in text.splitlines() if line.startswith("File: ")]


def by_node(events: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    return {e.get("node", ""): e for e in events}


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
            "NO_PROXY": "127.0.0.1,localhost",
            "no_proxy": "127.0.0.1,localhost",
        }
    finally:
        server.shutdown()
        server.server_close()


# ------------------------------------------------------------------ tests


class TestI3Integration:
    def test_A_I3_1_pr_sha_thread_end_to_end(self, ws: Workspace):
        """A-I3-1 [guarda]: run with thread pr4-a1b2c3d4 and a fake model pauses at
        the gate, writes the checkpoint and can be continued with resume --approve."""
        thread = "pr4-a1b2c3d4"
        res = ws.run(thread, fake(MIXED))
        ok(res, "run")
        assert f"paused at human_gate: thread {thread}" in res.stdout, res.stdout
        assert (ws.ckpt / "checkpoints.db").is_file(), list(ws.ckpt.iterdir())
        ok(ws.resume(thread, "--approve", fake(MIXED)), "resume --approve")

    def test_A_I3_2_approve_writes_grounded_report(self, ws: Workspace):
        """A-I3-2 [guarda]: resume --approve writes <thread>.md starting with
        '# Code Review Report' and holding the grounded finding."""
        thread = "pr4-a1b2c3d4"
        res = ws.run(thread, fake(MIXED))
        ok(res, "run")
        assert "reviewer: ok attempts=1 kept=1" in res.stdout, res.stdout
        ok(ws.resume(thread, "--approve", fake(MIXED)), "resume --approve")
        text = ws.report(thread)
        assert text.startswith("# Code Review Report"), text[:200]
        assert "QA-I3 grounded claim on second line" in text, text
        assert "src/x.py:2" in text and "second_line = 2" in text, text

    def test_A_I3_3_reject_writes_no_report(self, ws: Workspace):
        """A-I3-3 [guarda]: resume --reject exits 0 and writes no <thread>.md."""
        thread = "pr5-deadbeef"
        ok(ws.run(thread, fake(MIXED)), "run")
        res = ws.resume(thread, "--reject", fake(MIXED))
        assert res.returncode == 0, f"{res.returncode}\n{res.stdout}\n{res.stderr}"
        assert not (ws.reports / f"{thread}.md").exists(), list(ws.reports.iterdir())

    def test_A_I3_4_stats_attempts_latency_result(self, ws: Workspace):
        """A-I3-4 [guarda] (fake provider): stats prints the exact header and one row
        per node, in graph order; tokens stay empty because fake:// supplies none."""
        thread = "pr6-cafef00d"
        ok(ws.run(thread, fake(MIXED)), "run")
        res = ws.stats(thread)
        ok(res, "stats")
        lines = res.stdout.splitlines()
        assert lines and lines[0] == STATS_HEADER, res.stdout
        rows = table_rows(res.stdout)
        assert [r[0] for r in rows] == list(NODES), res.stdout
        nodes = {r[0]: r for r in rows}
        assert all(len(r) == 5 for r in rows), rows
        assert nodes["reviewer"][1] == "1" and nodes["reviewer"][4] == "ok", rows
        assert nodes["security"][1] == "2" and nodes["security"][4] == "inconclusive", rows
        assert nodes["adversarial"][4] == "ok", rows
        for r in rows:
            assert r[2].isdigit(), f"latency_ms not an integer: {r}"
            assert r[3] == "", f"tokens must be empty without provider usage: {r}"

    @pending
    def test_A_I3_4_stats_tokens_when_provider_reports_them(
        self, ws: Workspace, openai_stub: dict[str, str]
    ):
        """A-I3-4 [novo] (R11): with an OpenAI-compatible provider whose responses carry
        usage.total_tokens = 4242 and one attempt per node, stats shows 4242 per node."""
        thread = "pr6-0b0e0c0d"
        prep(ws.run(thread, "openai://qa-stub", env=openai_stub), "run")
        res = ws.stats(thread)
        prep(res, "stats")
        rows = table_rows(res.stdout)
        if [r[0] for r in rows] != list(NODES) or any(r[1] != "1" for r in rows):
            pytest.fail(f"preparation: expected one attempt per node:\n{res.stdout}")
        for r in rows:
            assert r[3] == str(_Stub.TOKENS), f"tokens not reported: {r}"
            assert r[4] == "ok", r

    def test_A_I3_5_all_nodes_inconclusive(self, ws: Workspace):
        """A-I3-5 [guarda]: with fake_model_two_invalid.json every node prints
        '<node>: inconclusive attempts=2 kept=0 dropped=0', every node event of the
        .jsonl has result inconclusive, and approve writes 'No valid findings to report.'"""
        thread = "pr4-test"
        res = ws.run(thread, fake(TWO_INVALID))
        ok(res, "run")
        lines = res.stdout.splitlines()
        for node in NODES:
            assert f"{node}: inconclusive attempts=2 kept=0 dropped=0" in lines, res.stdout
        events = ws.node_events(thread)
        assert [e.get("node") for e in events] == list(NODES), events
        assert all(e.get("result") == "inconclusive" for e in events), events
        ok(ws.resume(thread, "--approve", fake(TWO_INVALID)), "resume --approve")
        assert "No valid findings to report." in ws.report(thread)

    def test_A_I3_6_report_lists_node_status(self, ws: Workspace):
        """A-I3-6 [guarda]: '## Node status' has one line per node in the exact format
        '- <node>: <status> (attempts: <n>)'."""
        thread = "pr8-12345678"
        ok(ws.run(thread, fake(MIXED)), "run")
        ok(ws.resume(thread, "--approve", fake(MIXED)), "resume --approve")
        text = ws.report(thread)
        assert "## Node status" in text, text
        section: list[str] = []
        for line in text.split("## Node status", 1)[1].splitlines()[1:]:
            if line.startswith("#"):
                break
            if line.startswith("- "):
                section.append(line)
        assert section == [
            "- reviewer: ok (attempts: 1)",
            "- security: inconclusive (attempts: 2)",
            "- adversarial: ok (attempts: 1)",
        ], section

    @pending
    def test_A_I3_7_off_by_one_lines_are_reanchored(self, ws: Workspace):
        """A-I3-7 [novo] (R5, blocking): the real-round fixture (evidence literal, lines
        13 and 15 instead of 14 and 16) keeps both findings at the corrected lines."""
        thread = "pr4-a1b2c3d4"
        res = ws.run(thread, fake(OFF_BY_ONE), diff=VULNERABLE_DIFF)
        prep(res, "run")
        lines = res.stdout.splitlines()
        for node in NODES:
            assert any(
                line.startswith(f"{node}: ok ") and line.endswith(" kept=2 dropped=0")
                for line in lines
            ), res.stdout
        prep(ws.resume(thread, "--approve", fake(OFF_BY_ONE)), "resume --approve")
        text = ws.report(thread)
        assert "File: src/auth.py:14" in text and "File: src/auth.py:16" in text, text
        assert "src/auth.py:13" not in text and "src/auth.py:15" not in text, text
        events = by_node(ws.node_events(thread))
        for node in NODES:
            reanchored = events.get(node, {}).get("reanchored")
            assert isinstance(reanchored, list), f"{node}: no reanchored list: {events.get(node)}"
            pairs = sorted(
                (r.get("file"), r.get("line_reported"), r.get("line")) for r in reanchored
            )
            assert pairs == [("src/auth.py", 13, 14), ("src/auth.py", 15, 16)], (node, reanchored)

    @pending
    def test_A_I3_8_out_of_tolerance_and_fabricated_are_dropped_with_reason(self, ws: Workspace):
        """A-I3-8 [novo] (R5, limit): the secret's evidence at line 18 (distance 4 from
        14) is dropped as line_out_of_tolerance with matches_at [14]; fabricated
        evidence is dropped as evidence_not_in_diff. No .jsonl line carries the text of
        a fixture evidence (fabricated included), and no dropped_findings item has the
        keys evidence or claim (desenho c40e88d)."""
        thread = "pr4-0badf00d"
        res = ws.run(thread, fake(OUT_OF_TOLERANCE), diff=VULNERABLE_DIFF)
        prep(res, "run")
        lines = res.stdout.splitlines()
        for node in ("reviewer", "security"):
            assert any(
                line.startswith(f"{node}: ") and line.endswith(" kept=0 dropped=1")
                for line in lines
            ), res.stdout
        events = by_node(ws.node_events(thread))
        reviewer = events.get("reviewer", {}).get("dropped_findings")
        assert isinstance(reviewer, list) and len(reviewer) == 1, events.get("reviewer")
        assert reviewer[0].get("reason") == "line_out_of_tolerance", reviewer
        assert reviewer[0].get("matches_at") == [14], reviewer
        assert reviewer[0].get("line") == 18, reviewer
        security = events.get("security", {}).get("dropped_findings")
        assert isinstance(security, list) and len(security) == 1, events.get("security")
        assert security[0].get("reason") == "evidence_not_in_diff", security
        assert security[0].get("matches_at") == [], security
        raw = ws.jsonl(thread).read_text()
        for text in (SECRET, FABRICATED_EVIDENCE):
            assert text not in raw, f"evidence text {text!r} leaked into the .jsonl"
        for node, event in events.items():
            for item in event.get("dropped_findings") or []:
                leaked = {"evidence", "claim"} & set(item)
                assert not leaked, f"{node}: dropped_findings item has {leaked}: {item}"

    @pending
    def test_A_I3_9_readmes_document_contract_and_quickstart_works(self, ws: Workspace):
        """A-I3-9 [novo] (R6, R13): both READMEs carry the quickstart lines, a title with
        projectAgents and the contract literals; running the quickstart (dirs in
        tmp_path) gives a report with three findings."""
        for name in ("README.md", "README.pt_BR.md"):
            text = (ROOT / name).read_text()
            assert QS_RUN in text and QS_RESUME in text, f"{name}: quickstart lines missing"
            titles = [line for line in text.splitlines() if line.startswith("#")]
            assert any("projectAgents" in t for t in titles), f"{name}: no projectAgents title"
            missing = [lit for lit in README_LITERALS if lit not in text]
            assert not missing, f"{name}: missing {missing}"
        assert QUICKSTART_FIXTURE.is_file(), f"{QUICKSTART_FIXTURE} missing"
        prep(ws.quickstart(QS_RUN), "quickstart run")
        prep(ws.quickstart(QS_RESUME), "quickstart resume")
        text = ws.report("demo1")
        assert "No valid findings" not in text, text
        assert len(report_findings(text)) == 3, text

    @pending
    def test_A_I3_10_approve_decision_event_with_by_and_sha(self, ws: Workspace):
        """A-I3-10 [novo] (R7): resume --approve --by qa --sha <40 hex> appends a
        human_decision event as the last .jsonl line; the whole stats stdout, unfiltered,
        is the header plus exactly the three node rows, none with human_gate."""
        thread = "pr4-a1b2c3d4"
        prep(ws.run(thread, fake(MIXED)), "run")
        res = ws.resume(thread, "--approve", fake(MIXED), extra=["--by", "qa", "--sha", SHA40])
        assert res.returncode == 0, f"{res.returncode}\n{res.stdout}\n{res.stderr}"
        last = ws.events(thread)[-1]
        assert last.get("event") == "human_decision", last
        assert last.get("node") == "human_gate", last
        assert last.get("thread_id") == thread, last
        assert last.get("decision") == "approve", last
        assert last.get("by") == "qa", last
        assert last.get("sha") == SHA40, last
        assert TS_RE.match(str(last.get("ts"))), last
        stats = ws.stats(thread)
        prep(stats, "stats")
        assert_stats_three_node_rows(stats.stdout)

    @pending
    def test_A_I3_10_reject_decision_event_without_by_and_sha(self, ws: Workspace):
        """A-I3-10 [novo] (R7): resume --reject without --by/--sha appends a
        human_decision event with decision reject, by None and sha None; the whole stats
        stdout, unfiltered, is the header plus exactly the three node rows."""
        thread = "pr5-deadbeef"
        prep(ws.run(thread, fake(MIXED)), "run")
        prep(ws.resume(thread, "--reject", fake(MIXED)), "resume --reject")
        last = ws.events(thread)[-1]
        assert last.get("event") == "human_decision", last
        assert last.get("decision") == "reject", last
        assert "by" in last and last["by"] is None, last
        assert "sha" in last and last["sha"] is None, last
        assert TS_RE.match(str(last.get("ts"))), last
        stats = ws.stats(thread)
        prep(stats, "stats")
        assert_stats_three_node_rows(stats.stdout)

    @pending
    def test_A_I3_11_second_resume_is_refused(self, ws: Workspace):
        """A-I3-11 [novo] (R12): a second resume on a decided thread exits 1 with
        'is not waiting at human_gate' and changes neither the .jsonl nor the .md."""
        thread = "pr4-a1b2c3d4"
        prep(ws.run(thread, fake(MIXED)), "run")
        prep(ws.resume(thread, "--approve", fake(MIXED)), "resume --approve")
        jsonl_before = ws.jsonl(thread).read_bytes()
        md_before = (ws.reports / f"{thread}.md").read_bytes()
        res = ws.resume(thread, "--reject", fake(MIXED))
        assert res.returncode == 1, f"{res.returncode}\n{res.stdout}\n{res.stderr}"
        assert "is not waiting at human_gate" in res.stderr, res.stderr
        assert ws.jsonl(thread).read_bytes() == jsonl_before
        assert (ws.reports / f"{thread}.md").read_bytes() == md_before

    @pending
    @pytest.mark.parametrize("state", ["stopped_at_gate", "decided"])
    def test_A_I3_11_second_run_is_refused(self, ws: Workspace, state: str):
        """A-I3-11 [novo] (R12): a second run on the same thread exits 1 with
        'already exists' and does not change the .jsonl, both with the thread stopped
        at the gate (after the first run) and already decided (after resume --approve),
        as in D-I3-20 (desenho c40e88d)."""
        thread = "pr4-a1b2c3d4"
        prep(ws.run(thread, fake(MIXED)), "run")
        if state == "decided":
            prep(ws.resume(thread, "--approve", fake(MIXED)), "resume --approve")
        md = ws.reports / f"{thread}.md"
        md_before = md.read_bytes() if state == "decided" else None
        jsonl_before = ws.jsonl(thread).read_bytes()
        res = ws.run(thread, fake(MIXED))
        assert res.returncode == 1, f"{res.returncode}\n{res.stdout}\n{res.stderr}"
        assert "already exists" in res.stderr, res.stderr
        assert ws.jsonl(thread).read_bytes() == jsonl_before
        if md_before is not None:
            assert md.read_bytes() == md_before

    @pending
    def test_A_I3_12_mcp_calls_per_node_and_no_evidence_text(self, ws: Workspace):
        """A-I3-12 [novo] (R8, R10): with the quickstart, only the reviewer event has
        one mcp_tool_calls item; every node event has schema 1 and the reanchored and
        dropped_findings lists; no .jsonl line carries evidence text."""
        assert QUICKSTART_FIXTURE.is_file(), f"{QUICKSTART_FIXTURE} missing"
        prep(ws.quickstart(QS_RUN), "quickstart run")
        events = ws.node_events("demo1")
        nodes = by_node(events)
        assert [e.get("node") for e in events] == list(NODES), events
        reviewer_calls = nodes["reviewer"].get("mcp_tool_calls")
        assert isinstance(reviewer_calls, list) and len(reviewer_calls) == 1, nodes["reviewer"]
        assert nodes["security"].get("mcp_tool_calls") == [], nodes["security"]
        assert nodes["adversarial"].get("mcp_tool_calls") == [], nodes["adversarial"]
        for e in events:
            assert e.get("schema") == 1, e
            assert isinstance(e.get("reanchored"), list), e
            assert isinstance(e.get("dropped_findings"), list), e
        assert SECRET not in ws.jsonl("demo1").read_text()

    @pending
    def test_A_I3_13_strict_msgpack_resume_works_without_warnings(self, tmp_path: Path):
        """A-I3-13 [novo] (R9): with LANGGRAPH_STRICT_MSGPACK=true the quickstart run and
        resume --approve exit 0 and the report has three findings; no step (with or
        without the variable) prints a deserialization warning on stderr."""
        assert QUICKSTART_FIXTURE.is_file(), f"{QUICKSTART_FIXTURE} missing"
        stderrs: list[str] = []
        for label, env in (("default", None), ("strict", {"LANGGRAPH_STRICT_MSGPACK": "true"})):
            leg = Workspace(tmp_path / label)
            for line in (QS_RUN, QS_RESUME):
                res = leg.quickstart(line, env)
                if label == "default":
                    prep(res, f"{label}: {line}")
                else:
                    assert res.returncode == 0, f"{label}: {res.returncode}\n{res.stderr}"
                stderrs.append(res.stderr)
            text = leg.report("demo1")
            assert len(report_findings(text)) == 3, f"{label}:\n{text}"
        for err in stderrs:
            for warning in DESERIALIZATION_WARNINGS:
                assert warning not in err, err

    def test_A_I3_14_run_without_thread_exits_2(self, tmp_path: Path):
        """A-I3-14 [guarda] (R4): `review run x.diff` without --thread exits 2."""
        res = review(["run", str(tmp_path / "x.diff")])
        assert res.returncode == 2, f"{res.returncode}\n{res.stdout}\n{res.stderr}"
