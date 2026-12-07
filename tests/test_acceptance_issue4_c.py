"""Black-box acceptance tests for issue #4, remaining items (docs/desenho/4-c.md).

Only the CLI, the MCP server over stdio and the files the design names as
outputs (the per-thread JSONL and pyproject metadata) are used. No network.
Tests marked xfail(strict=True, raises=AssertionError) are pending until the
dev implements the item; the dev removes the mark in the task PR.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import tomllib
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent
FIXTURES_DIR = Path(__file__).parent / "acceptance_data"
SECRET = "sk-live-QA-SECRET-0123456789"
RAW_SENTINEL = "RAW-PROVIDER-OUTPUT-SENTINEL"

HUNK_DIFF = """diff --git a/src/a.py b/src/a.py
index 1..2 100644
--- a/src/a.py
+++ b/src/a.py
@@ -1,2 +1,3 @@
 def a():
+    alpha_marker = 1
     return 1
diff --git a/src/b.py b/src/b.py
index 1..2 100644
--- a/src/b.py
+++ b/src/b.py
@@ -1,2 +1,3 @@
 def b():
+    beta_marker = 2
     return 2
"""

# New-file lines 1..3 are added; line 2 is `second_line = 2` or an empty line.
GROUND_FULL = """diff --git a/src/x.py b/src/x.py
index 1..2 100644
--- a/src/x.py
+++ b/src/x.py
@@ -1,1 +1,4 @@
+first_line = 1
+second_line = 2
+third_line = 3
 x = 0
"""
GROUND_EMPTY_MID = GROUND_FULL.replace("+second_line = 2\n", "+\n")


def cli(args: list[str], env: dict[str, str] | None = None) -> subprocess.CompletedProcess:
    run_env = os.environ.copy()
    run_env.pop("REVIEW_API_KEY", None)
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


def run_review(
    tmp_path: Path,
    thread: str,
    fixture: Path | str,
    diff_text: str = HUNK_DIFF,
    env: dict | None = None,
) -> tuple[subprocess.CompletedProcess, Path, Path]:
    diff = tmp_path / f"{thread}.diff"
    diff.write_text(diff_text)
    ckpt = tmp_path / "checkpoints"
    reports = tmp_path / "reports"
    ckpt.mkdir(exist_ok=True)
    reports.mkdir(exist_ok=True)
    spec = fixture if str(fixture).startswith("fake://") else f"fake://{fixture}"
    result = cli(
        [
            "run",
            str(diff),
            "--thread",
            thread,
            "--checkpoint-dir",
            str(ckpt),
            "--reports-dir",
            str(reports),
            "--model",
            spec,
        ],
        env=env,
    )
    assert result.returncode == 0, (
        f"run failed ({result.returncode}):\n{result.stdout}\n{result.stderr}"
    )
    return result, ckpt, reports


def stats(thread: str, ckpt: Path, reports: Path) -> subprocess.CompletedProcess:
    return cli(["stats", thread, "--checkpoint-dir", str(ckpt), "--reports-dir", str(reports)])


def table_rows(stdout: str) -> dict[str, list[str]]:
    """Rows of the stats table keyed by node (columns: node attempts latency_ms tokens result)."""
    rows = {}
    for line in stdout.splitlines():
        parts = line.split()
        if parts and parts[0] in ("reviewer", "security", "adversarial"):
            rows[parts[0]] = parts
    return rows


def jsonl_events(reports: Path, thread: str) -> list[dict]:
    path = reports / f"{thread}.jsonl"
    assert path.exists(), f"telemetry file not written: {path}"
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


pending = pytest.mark.xfail(strict=True, raises=AssertionError)


# ---------------------------------------------------------------- C1 (MCP)

MCP_ASSUMPTION = (
    "A4-C1 assumption: server started as `mcp_server.py --diff <path>`; see PR (open question)."
)


def _mcp_session_call(diff_path: Path, calls: list[tuple[str, dict]]):
    """Start the stdio server bound to the synthetic diff and perform the calls."""
    import asyncio

    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    params = StdioServerParameters(
        command="uv",
        args=["run", "python", "src/review_graph/mcp_server.py", "--diff", str(diff_path)],
        cwd=str(ROOT),
    )

    async def go():
        out = []
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                names = [t.name for t in (await session.list_tools()).tools]
                assert "read_diff_hunk" in names, f"tool not exposed: {names}"
                for name, args in calls:
                    try:
                        out.append(("ok", await session.call_tool(name, args)))
                    except Exception as exc:  # protocol-level validation error
                        out.append(("error", exc))
                # the server must still answer after the calls (no crash)
                await session.list_tools()
        return out

    try:
        return asyncio.run(asyncio.wait_for(go(), timeout=90))
    except BaseException as exc:  # server missing/crashed: a failed acceptance, not a setup error
        if isinstance(exc, KeyboardInterrupt):
            raise
        raise AssertionError(f"MCP server session failed: {exc!r}") from exc


def _text(result) -> str:
    return "".join(getattr(c, "text", "") for c in result.content)


class TestC1McpReadDiffHunk:
    def test_A4_C1_1_returns_requested_hunk_only(self, tmp_path: Path):
        """A4-C1-1: Given a synthetic diff containing a known file and changed line,
        when a client calls read_diff_hunk through the local MCP server,
        then the returned text contains exactly the requested hunk and no unrelated file."""
        diff = tmp_path / "ctx.diff"
        diff.write_text(HUNK_DIFF)
        [(kind, res)] = _mcp_session_call(
            diff, [("read_diff_hunk", {"file": "src/a.py", "line": 2})]
        )
        assert kind == "ok" and not res.isError, res
        text = _text(res)
        assert "alpha_marker = 1" in text
        assert "beta_marker" not in text and "src/b.py" not in text

    def test_A4_C1_2_unknown_file_or_line_is_not_found_without_crash(self, tmp_path: Path):
        """A4-C1-2: Given an unknown file or line outside the diff, when the tool is
        called through MCP, then it returns the documented not-found result without
        traceback or process crash."""
        diff = tmp_path / "ctx.diff"
        diff.write_text(HUNK_DIFF)
        calls = [
            ("read_diff_hunk", {"file": "src/missing.py", "line": 1}),
            ("read_diff_hunk", {"file": "src/a.py", "line": 999}),
        ]
        results = _mcp_session_call(diff, calls)
        for kind, res in results:
            assert kind == "ok", f"not-found must be a normal result, got protocol error: {res}"
            text = _text(res)
            assert "Traceback" not in text
            assert "alpha_marker" not in text and "beta_marker" not in text

    def test_A4_C1_3_invalid_input_is_rejected(self, tmp_path: Path):
        """A4-C1-3: Given an empty file name or non-positive line, when the tool is
        called, then the request is rejected as invalid and no filesystem path is opened."""
        diff = tmp_path / "ctx.diff"
        diff.write_text(HUNK_DIFF)
        invalid = [
            ("read_diff_hunk", {"file": "", "line": 2}),
            ("read_diff_hunk", {"file": "src/a.py", "line": 0}),
            ("read_diff_hunk", {"file": "src/a.py", "line": -3}),
        ]
        escape = ("read_diff_hunk", {"file": "/etc/passwd", "line": 1})
        results = _mcp_session_call(diff, [*invalid, escape])
        for kind, res in results[:3]:
            assert kind == "error" or res.isError, "invalid input must be rejected, not answered"
        kind, res = results[3]
        if kind == "ok":
            assert "root:" not in _text(res), "arbitrary filesystem path was read"

    def test_A4_C1_4_offline_run_with_mcp_reaches_human_gate(self, tmp_path: Path):
        """A4-C1-4: Given a complete offline review run with the local MCP fixture,
        when the reviewer requests evidence, then the graph obtains the hunk through
        the MCP client and the run still reaches human_gate."""
        diff = tmp_path / "ctx.diff"
        diff.write_text(HUNK_DIFF)
        [(kind, res)] = _mcp_session_call(
            diff, [("read_diff_hunk", {"file": "src/b.py", "line": 2})]
        )
        assert kind == "ok" and "beta_marker" in _text(res)

        # Create a model fixture that returns a finding matching the diff (src/b.py line 2)
        fixture = tmp_path / "mcp_model.json"
        fixture.write_text(
            json.dumps(
                {
                    "responses": {
                        "reviewer": {
                            "findings": [
                                {
                                    "file": "src/b.py",
                                    "line": 2,
                                    "severity": "high",
                                    "claim": "Test finding",
                                    "evidence": "beta_marker = 2",
                                }
                            ],
                            "decision": "continue",
                        }
                    }
                }
            )
        )

        result, ckpt, reports = run_review(tmp_path, "mcp-run", fixture)
        assert result.stdout.splitlines()[-1] == "paused at human_gate: thread mcp-run"
        # Verify the graph actually called the MCP tool (recorded in telemetry/state)
        telemetry_path = reports / "mcp-run.jsonl"
        assert telemetry_path.exists(), "Telemetry file should exist"
        events = [
            json.loads(line) for line in telemetry_path.read_text().splitlines() if line.strip()
        ]
        # Look for MCP tool call recording in reviewer node
        mcp_calls = [e for e in events if e.get("node") == "reviewer" and e.get("mcp_tool_calls")]
        assert mcp_calls, "Reviewer node should have recorded MCP tool calls in telemetry"
        # Verify the tool call details
        calls = mcp_calls[0]["mcp_tool_calls"]
        assert any(
            c["tool"] == "read_diff_hunk" and c["file"] == "src/b.py" and c["line"] == 2
            for c in calls
        )


# ---------------------------------------------------------------- C2 (stats)


class TestC2Stats:
    def test_A4_C2_1_row_per_node_in_graph_order(self, tmp_path: Path):
        """A4-C2-1: Given a completed run with deterministic fake responses, when
        review stats <thread> is executed, then stdout contains one row per node
        with the recorded attempts, latency, and result in graph order."""
        _, ckpt, reports = run_review(tmp_path, "st1", FIXTURES_DIR / "fake_model_approve.json")
        res = stats("st1", ckpt, reports)
        assert res.returncode == 0, res.stderr
        assert "Traceback" not in res.stderr
        header = res.stdout.splitlines()[0].split()
        assert header == ["node", "attempts", "latency_ms", "tokens", "result"], res.stdout
        order = [ln.split()[0] for ln in res.stdout.splitlines()[1:] if ln.strip()]
        assert order == ["reviewer", "security", "adversarial"], res.stdout
        events = {e["node"]: e for e in jsonl_events(reports, "st1")}
        for node, row in table_rows(res.stdout).items():
            assert row[1] == str(events[node]["attempts"])
            assert row[2] == str(events[node]["latency_ms"])
            assert row[-1] == str(events[node]["result"])

    def test_A4_C2_2_invalid_response_shows_two_attempts_inconclusive(self, tmp_path: Path):
        """A4-C2-2: Given a run with one invalid node response, when stats is
        requested, then that node reports attempts=2 and result=inconclusive."""
        _, ckpt, reports = run_review(tmp_path, "st2", FIXTURES_DIR / "fake_model_two_invalid.json")
        res = stats("st2", ckpt, reports)
        assert res.returncode == 0, res.stderr
        row = table_rows(res.stdout)["reviewer"]
        assert row[1] == "2" and row[-1] == "inconclusive", res.stdout

    def test_A4_C2_3_threads_are_isolated(self, tmp_path: Path):
        """A4-C2-3: Given two threads in the same reports directory, when stats is
        requested for one thread, then no row from the other thread appears."""
        _, ckpt, reports = run_review(tmp_path, "iso-a", FIXTURES_DIR / "fake_model_approve.json")
        run_review(tmp_path, "iso-b", FIXTURES_DIR / "fake_model_two_invalid.json")
        res = stats("iso-a", ckpt, reports)
        assert res.returncode == 0, res.stderr
        rows = table_rows(res.stdout)
        assert list(rows) == ["reviewer", "security", "adversarial"]
        assert rows["reviewer"][-1] != "inconclusive", "row of the other thread leaked"
        assert "iso-b" not in res.stdout
        assert {e["thread_id"] for e in jsonl_events(reports, "iso-a")} == {"iso-a"}

    def test_A4_C2_4_no_secret_in_stdout_or_jsonl(self, tmp_path: Path):
        """A4-C2-4: Given telemetry containing a provider specification with a
        secret-like value, when stats is requested, then stdout and the JSONL file
        contain neither the key nor authorization material."""
        secret_dir = tmp_path / SECRET
        secret_dir.mkdir()
        fixture = secret_dir / "m.json"
        fixture.write_text((FIXTURES_DIR / "fake_model_approve.json").read_text())
        env = {"REVIEW_API_KEY": SECRET}
        _, ckpt, reports = run_review(tmp_path, "sec", fixture, env=env)
        res = cli(
            ["stats", "sec", "--checkpoint-dir", str(ckpt), "--reports-dir", str(reports)], env=env
        )
        assert res.returncode == 0, res.stderr
        assert SECRET not in res.stdout + res.stderr
        raw = (reports / "sec.jsonl").read_text()
        assert SECRET not in raw
        assert not re.search(r"(?i)authorization|bearer", raw)
        assert all("model" in e for e in jsonl_events(reports, "sec"))

    def test_A4_C2_5_unknown_thread_exits_1_with_short_message(self, tmp_path: Path):
        """A4-C2-5: Given an unknown thread, when stats is requested, then the
        command exits 1 with a short review: message and no traceback."""
        ckpt, reports = tmp_path / "c", tmp_path / "r"
        ckpt.mkdir()
        reports.mkdir()
        res = stats("nope-thread", ckpt, reports)
        assert res.returncode == 1, (res.returncode, res.stdout, res.stderr)
        assert "review: no stats for thread nope-thread" in res.stdout + res.stderr
        assert "Traceback" not in res.stdout + res.stderr


# ---------------------------------------------------------------- C3 (small items)


def _grounding_fixture(tmp_path: Path, evidence: str, line: int = 1) -> Path:
    path = tmp_path / "ground.json"
    finding = {
        "file": "src/x.py",
        "line": line,
        "severity": "high",
        "claim": "c",
        "evidence": evidence,
    }
    path.write_text(
        json.dumps({"responses": {"reviewer": {"findings": [finding], "decision": "continue"}}})
    )
    return path


def _reviewer_line(result: subprocess.CompletedProcess) -> str:
    return next(ln for ln in result.stdout.splitlines() if ln.startswith("reviewer:"))


class TestC3SmallItems:
    def test_A4_C3_1_pydantic_is_a_direct_dependency(self):
        """A4-C3-1: Given a clean environment, when dependencies are installed from
        the project metadata and the test suite runs, then imports of the Pydantic
        models succeed without relying on a transitive dependency."""
        deps = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]["dependencies"]
        specs = [d.replace(" ", "") for d in deps if re.match(r"(?i)pydantic(?![\w-])", d.strip())]
        assert specs, f"pydantic not declared directly: {deps}"
        assert any(">=2" in s for s in specs), specs

    def test_A4_C3_2_run_resume_behaviour_unchanged(self, tmp_path: Path):
        """A4-C3-2: Given valid run and resume invocations, when the CLI is executed,
        then exit codes and observable output remain unchanged and no traceback occurs."""
        result, ckpt, reports = run_review(
            tmp_path, "c32", FIXTURES_DIR / "fake_model_approve.json"
        )
        assert result.stdout.splitlines()[-1] == "paused at human_gate: thread c32"
        assert "Traceback" not in result.stderr
        for flag in ("--approve",):
            res = cli(
                [
                    "resume",
                    "c32",
                    flag,
                    "--checkpoint-dir",
                    str(ckpt),
                    "--reports-dir",
                    str(reports),
                    "--model",
                    f"fake://{FIXTURES_DIR / 'fake_model_approve.json'}",
                ]
            )
            assert res.returncode == 0 and "Traceback" not in res.stderr, res.stderr
        assert (reports / "c32.md").exists()

    def test_A4_C3_3_empty_evidence_line_is_not_a_wildcard(self, tmp_path: Path):
        """A4-C3-3: Given evidence with an empty middle line and a diff with a
        non-empty line at that position, when grounding runs, then the finding is discarded."""
        fx = _grounding_fixture(tmp_path, "first_line = 1\n\nthird_line = 3")
        result, _, _ = run_review(tmp_path, "g3", fx, GROUND_FULL)
        assert _reviewer_line(result) == "reviewer: ok attempts=1 kept=0 dropped=1"

    def test_A4_C3_4_empty_evidence_line_matches_real_empty_line(self, tmp_path: Path):
        """A4-C3-4: Given evidence with an empty line and a diff with a genuinely
        empty corresponding line, when grounding runs, then the finding is retained."""
        fx = _grounding_fixture(tmp_path, "first_line = 1\n\nthird_line = 3")
        result, _, _ = run_review(tmp_path, "g4", fx, GROUND_EMPTY_MID)
        assert _reviewer_line(result) == "reviewer: ok attempts=1 kept=1 dropped=0"

    @pytest.mark.parametrize(
        "evidence",
        [
            "first_line = 9\nsecond_line = 2",  # one character differs
            "first_line = 1second_line = 2",  # line boundary removed
            "first_line = 1\nthird_line = 3",  # a line skipped
        ],
    )
    def test_A4_C3_5_one_character_or_boundary_difference_is_dropped(
        self, tmp_path: Path, evidence: str
    ):
        """A4-C3-5: Given evidence that differs by one character or line boundary,
        when grounding runs, then the finding is discarded."""
        fx = _grounding_fixture(tmp_path, evidence)
        result, _, _ = run_review(tmp_path, "g5", fx, GROUND_FULL)
        assert _reviewer_line(result) == "reviewer: ok attempts=1 kept=0 dropped=1"

    def test_A4_C3_5_control_exact_multiline_is_kept(self, tmp_path: Path):
        """A4-C3-5 control: exact multiline evidence is kept."""
        fx = _grounding_fixture(tmp_path, "first_line = 1\nsecond_line = 2")
        result, _, _ = run_review(tmp_path, "g5c", fx, GROUND_FULL)
        assert _reviewer_line(result) == "reviewer: ok attempts=1 kept=1 dropped=0"


# ---------------------------------------------------------------- C4 (offline parts only)


class TestC4OfflineParts:
    def test_A4_C4_1_normal_runs_need_no_provider_key(self, tmp_path: Path):
        """A4-C4-1: Given no provider key in the environment, when the normal test
        suite runs, then no real-provider test performs a network request."""
        result, _, _ = run_review(tmp_path, "c41", FIXTURES_DIR / "fake_model_approve.json")
        assert result.stdout.splitlines()[-1] == "paused at human_gate: thread c41"

    def test_A4_C4_3_unknown_provider_fails_closed_with_short_message(self, tmp_path: Path):
        """A4-C4-3: Given a missing or invalid key, when a real provider is selected,
        then the command exits with a short review: error and no traceback or secret material."""
        diff = tmp_path / "d.diff"
        diff.write_text(HUNK_DIFF)
        res = cli(
            [
                "run",
                str(diff),
                "--thread",
                "c43",
                "--checkpoint-dir",
                str(tmp_path / "c"),
                "--reports-dir",
                str(tmp_path / "r"),
                "--model",
                "nonexistent://model",
            ],
            env={"REVIEW_API_KEY": SECRET},
        )
        out = res.stdout + res.stderr
        assert res.returncode == 1, out
        assert "review:" in res.stderr and "Traceback" not in out
        assert SECRET not in out

    def test_A4_C4_4_provider_timeout_counts_as_attempt_inconclusive_intact(self):
        """A4-C4-4: Given a provider timeout or HTTP error, when a node calls the provider,
        then the error counts as one attempt and the existing two-attempt inconclusive
        behavior remains intact. Tested via call_node_model with a raising fake provider."""
        from review_graph.nodes.common import call_node_model

        def raising_provider(node, prompt):
            raise RuntimeError("provider timeout")

        outcome = call_node_model("reviewer", "prompt", raising_provider)

        assert outcome.status == "inconclusive"
        assert outcome.attempts == 2
        assert outcome.error is not None
        assert "provider timeout" in outcome.error

    def test_A4_C4_5_invalid_json_follows_retry_and_raw_text_not_in_telemetry(self, tmp_path: Path):
        """A4-C4-5: Given a provider response containing invalid JSON, when the node
        validates it, then the existing schema/retry behavior is used and the raw
        response is not written to telemetry."""
        fixture = tmp_path / "raw.json"
        fixture.write_text(json.dumps({"responses": {"reviewer": f"{RAW_SENTINEL} {{not json"}}))
        result, _, reports = run_review(tmp_path, "c45", fixture)
        assert "reviewer: inconclusive attempts=2 kept=0 dropped=0" in result.stdout.splitlines()
        assert RAW_SENTINEL not in result.stdout + result.stderr
        events = jsonl_events(reports, "c45")
        assert RAW_SENTINEL not in (reports / "c45.jsonl").read_text()
        assert next(e for e in events if e["node"] == "reviewer")["attempts"] == 2

    @pytest.mark.skipif(
        not (
            os.environ.get("REVIEW_API_KEY")
            and os.environ.get("REVIEW_REAL_PROVIDER_SMOKE") == "1"
            and os.environ.get("REVIEW_SMOKE_MODEL_SPEC")
        ),
        reason="opt-in real-provider smoke: needs REVIEW_API_KEY, REVIEW_REAL_PROVIDER_SMOKE=1 and "
        "REVIEW_SMOKE_MODEL_SPEC (provider not chosen yet)",
    )
    def test_A4_C4_2_real_provider_smoke(self, tmp_path: Path):
        """A4-C4-2: Given a valid provider key and explicit opt-in environment
        configuration, when the real-provider smoke test runs, then one synthetic
        diff reaches human_gate or returns a documented provider error; the test
        records provider/model and timing but never records the key."""
        diff = tmp_path / "s.diff"
        diff.write_text(HUNK_DIFF)
        key = os.environ["REVIEW_API_KEY"]
        res = subprocess.run(
            [
                "uv",
                "run",
                "python",
                "src/review_graph/cli.py",
                "run",
                str(diff),
                "--thread",
                "smoke",
                "--checkpoint-dir",
                str(tmp_path / "c"),
                "--reports-dir",
                str(tmp_path / "r"),
                "--model",
                os.environ["REVIEW_SMOKE_MODEL_SPEC"],
            ],
            capture_output=True,
            text=True,
            cwd=ROOT,
            check=False,
            timeout=120,
        )
        out = res.stdout + res.stderr
        assert key not in out
        assert "Traceback" not in out
        assert (
            res.stdout.splitlines()[-1] == "paused at human_gate: thread smoke"
            or "review:" in res.stderr
        )
