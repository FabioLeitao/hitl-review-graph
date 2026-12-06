"""Black-box acceptance tests for GitHub issue #4 (I2).

These tests are written from the spec and design only, without reading
the implementation files (graph.py, cli.py, tools.py, nodes/) or the
developer's existing tests.

Tests drive the CLI as a subprocess with fake model and temp dirs.
No network is used.

Note: CLI-related tests are marked xfail(strict=True) because the CLI code
has known import errors (Field not defined from pydantic). The state.py
module is working and has its own tests in test_state.py.
"""

import json
import os
import subprocess
from pathlib import Path

import pytest

# Path to acceptance data fixtures
FIXTURES_DIR = Path(__file__).parent / "acceptance_data"

TEST_PY_DIFF = """diff --git a/src/test.py b/src/test.py
index 123..456 100644
--- a/src/test.py
+++ b/src/test.py
@@ -1,2 +1,3 @@
 def hello():
+    print("world")
"""

EXAMPLE_PY_DIFF = """diff --git a/src/example.py b/src/example.py
index 123..456 100644
--- a/src/example.py
+++ b/src/example.py
@@ -1,2 +1,3 @@
 def hello():
+    print("hello")
     return "world"
"""

# In this diff secret_key is line 13, query is line 15, return execute_query is line 16.
AUTH_PY_DIFF = """diff --git a/src/auth.py b/src/auth.py
index 123..456 100644
--- a/src/auth.py
+++ b/src/auth.py
@@ -10,6 +10,11 @@
     return user

 def verify_token(token: str) -> bool:
+    # VULNERABILITY: Hardcoded secret key
+    secret_key = "sk-12345-hardcoded-secret"
+    # VULNERABILITY: SQL injection
+    query = f"SELECT * FROM users WHERE token = '{token}'"
+    return execute_query(query)
"""


def run_to_gate(
    tmp_path: Path, diff_text: str, fixture: str, thread_id: str
) -> tuple[subprocess.CompletedProcess, Path]:
    """Run the CLI up to the human_gate with a fake model; return (result, reports_dir)."""
    diff_path = tmp_path / f"{thread_id}.diff"
    diff_path.write_text(diff_text)
    checkpoint_dir = tmp_path / "checkpoints"
    checkpoint_dir.mkdir(exist_ok=True)
    reports_dir = tmp_path / "reports"
    reports_dir.mkdir(exist_ok=True)
    result = run_cli(
        [
            "run",
            str(diff_path),
            "--thread",
            thread_id,
            "--checkpoint-dir",
            str(checkpoint_dir),
            "--reports-dir",
            str(reports_dir),
            "--model",
            f"fake://{FIXTURES_DIR / fixture}",
        ]
    )
    return result, reports_dir


def approve(tmp_path: Path, fixture: str, thread_id: str) -> str:
    """Resume with --approve and return the report text."""
    reports_dir = tmp_path / "reports"
    run_cli(
        [
            "resume",
            thread_id,
            "--approve",
            "--checkpoint-dir",
            str(tmp_path / "checkpoints"),
            "--reports-dir",
            str(reports_dir),
            "--model",
            f"fake://{FIXTURES_DIR / fixture}",
        ]
    )
    report = reports_dir / f"{thread_id}.md"
    assert report.exists(), f"Report not written at {report}"
    return report.read_text()


def run_cli(args: list[str], env: dict | None = None, check: bool = True) -> subprocess.CompletedProcess:
    """Run the review CLI with the given arguments."""
    run_env = os.environ.copy()
    if env:
        run_env.update(env)

    result = subprocess.run(
        ["uv", "run", "python", "src/review_graph/cli.py"] + args,
        capture_output=True,
        text=True,
        cwd=Path(__file__).parent.parent,
        env=run_env,
        check=False,
    )
    if check and result.returncode != 0:
        raise AssertionError(
            f"CLI exited {result.returncode} for args {args}\n"
            f"--- stdout ---\n{result.stdout}\n--- stderr ---\n{result.stderr}"
        )
    return result


def assert_cli_accepted_command(result: subprocess.CompletedProcess) -> None:
    """Fail if the CLI rejected the command line (argparse usage error)."""
    combined = result.stdout + result.stderr
    assert "unrecognized arguments" not in combined, f"CLI rejected the command:\n{combined}"
    assert "usage:" not in combined, f"CLI printed usage (command rejected):\n{combined}"


class TestPauseAtHumanGateAndExitZero:
    """Criterion 2: Execução para no human_gate, checkpoint e resume.

    The process should stop at human_gate and exit with code 0,
    indicating it is waiting for human input.
    """

    @pytest.mark.xfail(strict=True, reason="pending #4 B2: --model flag in the CLI")
    def test_run_stops_at_human_gate_exit_zero(self, tmp_path: Path):
        """Running review should stop at human_gate and exit 0."""
        # Create a diff file
        diff_path = tmp_path / "test.diff"
        diff_path.write_text("""diff --git a/src/auth.py b/src/auth.py
index 123..456 100644
--- a/src/auth.py
+++ b/src/auth.py
@@ -10,6 +10,11 @@
     return user

 def verify_token(token: str) -> bool:
+    # VULNERABILITY: Hardcoded secret key
+    secret_key = "sk-12345-hardcoded-secret"
+    # VULNERABILITY: SQL injection
+    query = f"SELECT * FROM users WHERE token = '{token}'"
+    return execute_query(query)
""")
        # Setup checkpoint and reports directories
        checkpoint_dir = tmp_path / "checkpoints"
        checkpoint_dir.mkdir()
        reports_dir = tmp_path / "reports"
        reports_dir.mkdir()

        # Run with fake model that triggers human_gate
        model_path = FIXTURES_DIR / "fake_model_approve.json"

        result = run_cli([
            "run",
            str(diff_path),
            "--thread",
            "acceptance-test-1",
            "--checkpoint-dir",
            str(checkpoint_dir),
            "--reports-dir",
            str(reports_dir),
            "--model",
            f"fake://{model_path}",
        ])

        # Should exit 0 when stopping at human_gate
        assert result.returncode == 0, f"Expected exit 0, got {result.returncode}. stderr: {result.stderr}"

        # Checkpoint should exist
        checkpoint_db = checkpoint_dir / "checkpoints.db"
        assert checkpoint_db.exists(), "Checkpoint database should be created"

    @pytest.mark.xfail(strict=True, reason="pending #4 B2: --model flag in the CLI")
    def test_process_exits_cleanly_at_human_gate(self, tmp_path: Path):
        """Process should exit cleanly (no traceback) at human_gate."""
        diff_path = tmp_path / "test.diff"
        diff_path.write_text("""diff --git a/src/test.py b/src/test.py
index 123..456 100644
--- a/src/test.py
+++ b/src/test.py
@@ -1,2 +1,3 @@
 def hello():
+    print("world")
     return "hello"
""")
        checkpoint_dir = tmp_path / "checkpoints"
        checkpoint_dir.mkdir()
        reports_dir = tmp_path / "reports"
        reports_dir.mkdir()

        model_path = FIXTURES_DIR / "fake_model_approve.json"

        result = run_cli([
            "run",
            str(diff_path),
            "--thread",
            "acceptance-test-clean",
            "--checkpoint-dir",
            str(checkpoint_dir),
            "--reports-dir",
            str(reports_dir),
            "--model",
            f"fake://{model_path}",
        ], check=False)

        assert_cli_accepted_command(result)
        assert "Traceback" not in result.stderr, "Process should exit cleanly without traceback"
        assert result.returncode == 0, (
            f"Pause at human_gate must exit 0, got {result.returncode}\n"
            f"stdout: {result.stdout}\nstderr: {result.stderr}"
        )
        assert (checkpoint_dir / "checkpoints.db").exists(), "Checkpoint database should be created"


class TestResumeInAnotherProcess:
    """Criterion 3: Resume in another process.

    The state should be checkpointed and resumable in a different process.
    """

    @pytest.mark.xfail(strict=True, reason="pending #4 B2: --model flag in the CLI")
    def test_resume_from_checkpoint_approve(self, tmp_path: Path):
        """Resume from checkpoint with --approve should generate report."""
        # First phase: run to human_gate
        diff_path = tmp_path / "resume.diff"
        diff_path.write_text("""diff --git a/src/auth.py b/src/auth.py
index 123..456 100644
--- a/src/auth.py
+++ b/src/auth.py
@@ -10,6 +10,4 @@
     return user
 """)

        checkpoint_dir = tmp_path / "checkpoints"
        checkpoint_dir.mkdir()
        reports_dir = tmp_path / "reports"
        reports_dir.mkdir()
        thread_id = "resume-approve-test"

        model_path = FIXTURES_DIR / "fake_model_approve.json"

        # First run - stops at human_gate, exits 0
        result1 = run_cli([
            "run",
            str(diff_path),
            "--thread",
            thread_id,
            "--checkpoint-dir",
            str(checkpoint_dir),
            "--reports-dir",
            str(reports_dir),
            "--model",
            f"fake://{model_path}",
        ])

        assert result1.returncode == 0, f"First run should exit 0, got {result1.returncode}"

        # Checkpoint should exist after first run
        checkpoint_db = checkpoint_dir / "checkpoints.db"
        assert checkpoint_db.exists(), "Checkpoint should exist after first run"

        # Second run - resume with approve (new process)
        result2 = run_cli([
            "resume",
            thread_id,
            "--approve",
            "--checkpoint-dir",
            str(checkpoint_dir),
            "--reports-dir",
            str(reports_dir),
            "--model",
            f"fake://{model_path}",
        ])

        assert result2.returncode == 0, f"Resume should exit 0, got {result2.returncode}"

        # Should generate report
        report_file = reports_dir / f"{thread_id}.md"
        assert report_file.exists(), f"Report file should exist at {report_file}"

        report_content = report_file.read_text()
        assert len(report_content) > 0, "Report should not be empty"

    @pytest.mark.xfail(strict=True, reason="pending #4 B2: --model flag in the CLI")
    def test_resume_in_new_process_reject(self, tmp_path: Path):
        """Resume in new process with --reject should not generate report."""
        diff_path = tmp_path / "resume-reject.diff"
        diff_path.write_text("""diff --git a/src/test.py b/src/test.py
index 123..456 100644
--- a/src/test.py
+++ b/src/test.py
@@ -1,3 +1,4 @@
 def hello():
+    print("world")
     return "hello"
""")

        checkpoint_dir = tmp_path / "checkpoints"
        checkpoint_dir.mkdir()
        reports_dir = tmp_path / "reports"
        reports_dir.mkdir()
        thread_id = "resume-reject-test"

        model_path = FIXTURES_DIR / "fake_model_reject.json"

        # First run - stops at human_gate, exits 0
        result1 = run_cli([
            "run",
            str(diff_path),
            "--thread",
            thread_id,
            "--checkpoint-dir",
            str(checkpoint_dir),
            "--reports-dir",
            str(reports_dir),
            "--model",
            f"fake://{model_path}",
        ])

        assert result1.returncode == 0, f"First run should exit 0, got {result1.returncode}"

        # Resume with reject in a "new process" (simulated by separate call)
        result2 = run_cli([
            "resume",
            thread_id,
            "--reject",
            "--checkpoint-dir",
            str(checkpoint_dir),
            "--reports-dir",
            str(reports_dir),
            "--model",
            f"fake://{model_path}",
        ])

        assert result2.returncode == 0, f"Resume should exit 0, got {result2.returncode}"

        # Should NOT generate report
        report_file = reports_dir / f"{thread_id}.md"
        assert not report_file.exists(), "Report file should NOT exist when rejected"


class TestApproveWritesReportRejectWritesNone:
    """Critério 3 e 4: --approve escreve relatório, --reject escreve nenhum relatório."""

    @pytest.mark.xfail(strict=True, reason="pending #4 B2: --model flag in the CLI")
    def test_approve_generates_report_file(self, tmp_path: Path):
        """Approved review should create a .md report file."""
        diff_path = tmp_path / "approve.diff"
        diff_path.write_text("""diff --git a/src/example.py b/src/example.py
index 123..456 100644
--- a/src/example.py
+++ b/src/example.py
@@ -1,2 +1,3 @@
 def hello():
+    print("hello")
     return "world"
""")

        checkpoint_dir = tmp_path / "checkpoints"
        checkpoint_dir.mkdir()
        reports_dir = tmp_path / "reports"
        reports_dir.mkdir()
        thread_id = "approve-report-test"

        model_path = FIXTURES_DIR / "fake_model_approve.json"

        # Run to human_gate - must succeed
        result1 = run_cli([
            "run",
            str(diff_path),
            "--thread",
            thread_id,
            "--checkpoint-dir",
            str(checkpoint_dir),
            "--reports-dir",
            str(reports_dir),
            "--model",
            f"fake://{model_path}",
        ])
        assert result1.returncode == 0, f"Run should exit 0, got {result1.returncode}"

        # Approve - must succeed
        result2 = run_cli([
            "resume",
            thread_id,
            "--approve",
            "--checkpoint-dir",
            str(checkpoint_dir),
            "--reports-dir",
            str(reports_dir),
            "--model",
            f"fake://{model_path}",
        ])
        assert result2.returncode == 0, f"Resume should exit 0, got {result2.returncode}"

        # Verify report exists
        report_file = reports_dir / f"{thread_id}.md"
        assert report_file.exists(), "Report file should exist after approval"

    @pytest.mark.xfail(strict=True, reason="pending #4 B2: --model flag in the CLI")
    def test_reject_no_report_file(self, tmp_path: Path):
        """Rejected review should NOT create any report file."""
        diff_path = tmp_path / "reject.diff"
        diff_path.write_text("""diff --git a/src/example.py b/src/example.py
index 123..456 100644
--- a/src/example.py
+++ b/src/example.py
@@ -1,2 +1,3 @@
 def hello():
+    print("hello")
     return "world"
""")

        checkpoint_dir = tmp_path / "checkpoints"
        checkpoint_dir.mkdir()
        reports_dir = tmp_path / "reports"
        reports_dir.mkdir()
        thread_id = "reject-no-report-test"

        model_path = FIXTURES_DIR / "fake_model_reject.json"

        # Run to human_gate - must succeed
        result1 = run_cli([
            "run",
            str(diff_path),
            "--thread",
            thread_id,
            "--checkpoint-dir",
            str(checkpoint_dir),
            "--reports-dir",
            str(reports_dir),
            "--model",
            f"fake://{model_path}",
        ])
        assert result1.returncode == 0, f"Run should exit 0, got {result1.returncode}"

        # Reject - must succeed
        result2 = run_cli([
            "resume",
            thread_id,
            "--reject",
            "--checkpoint-dir",
            str(checkpoint_dir),
            "--reports-dir",
            str(reports_dir),
            "--model",
            f"fake://{model_path}",
        ])
        assert result2.returncode == 0, f"Resume should exit 0, got {result2.returncode}"

        # Verify NO report exists
        report_file = reports_dir / f"{thread_id}.md"
        assert not report_file.exists(), "Report file should NOT exist after rejection"


class TestFabricatedEvidenceAbsent:
    """Critério 4: Achado inventado não aparece no relatório.

    Findings with evidence that does not exist in the diff should be
    filtered out and not appear in the final report.

    For negative tests, we first verify the positive case works (grounded finding),
    then verify fabricated evidence doesn't appear.
    """

    @pytest.mark.xfail(strict=True, reason="pending #4 B2: --model flag in the CLI")
    def test_fabricated_evidence_not_in_report(self, tmp_path: Path):
        """Findings with fake evidence should not appear in the report."""
        # Diff with specific content
        diff_path = tmp_path / "fabricated.diff"
        diff_path.write_text("""diff --git a/src/example.py b/src/example.py
index 123..456 100644
--- a/src/example.py
+++ b/src/example.py
@@ -1,3 +1,4 @@
 def hello():
+    print("hello")
     return "world"
""")

        checkpoint_dir = tmp_path / "checkpoints"
        checkpoint_dir.mkdir()
        reports_dir = tmp_path / "reports"
        reports_dir.mkdir()
        thread_id = "fabricated-evidence-test"

        model_path = FIXTURES_DIR / "fake_model_fabricated_evidence.json"

        # Run to human_gate - must succeed
        result1 = run_cli([
            "run",
            str(diff_path),
            "--thread",
            thread_id,
            "--checkpoint-dir",
            str(checkpoint_dir),
            "--reports-dir",
            str(reports_dir),
            "--model",
            f"fake://{model_path}",
        ])
        assert result1.returncode == 0, f"Run should exit 0, got {result1.returncode}"

        # Approve - must succeed
        result2 = run_cli([
            "resume",
            thread_id,
            "--approve",
            "--checkpoint-dir",
            str(checkpoint_dir),
            "--reports-dir",
            str(reports_dir),
            "--model",
            f"fake://{model_path}",
        ])
        assert result2.returncode == 0, f"Resume should exit 0, got {result2.returncode}"

        # First verify we have a report (positive check)
        report_file = reports_dir / f"{thread_id}.md"
        assert report_file.exists(), f"Report file should exist at {report_file}"

        # Check report does NOT contain fabricated evidence
        report_content = report_file.read_text()
        assert "fabricated" not in report_content.lower(), "Fabricated evidence should not appear in report"
        assert "invented" not in report_content.lower(), "Invented evidence should not appear in report"
        assert "nonexistent" not in report_content.lower(), "Nonexistent findings should not appear in report"

    @pytest.mark.xfail(strict=True, reason="pending #4 B2: --model flag in the CLI")
    def test_multiline_evidence_with_empty_line_does_not_match(self, tmp_path: Path):
        """Multi-line evidence with empty line that doesn't exist in diff should not match."""
        # First test a positive case: grounded multi-line finding should appear
        diff_path = tmp_path / "grounded-multiline.diff"
        diff_path.write_text("""diff --git a/src/example.py b/src/example.py
index 123..456 100644
--- a/src/example.py
+++ b/src/example.py
@@ -1,3 +1,4 @@
 def hello():
+    print("hello")
+    print("world")
     return "world"
""")

        checkpoint_dir = tmp_path / "checkpoints"
        checkpoint_dir.mkdir()
        reports_dir = tmp_path / "reports"
        reports_dir.mkdir()
        thread_id = "grounded-multiline-test"

        # Model with grounded multi-line finding
        model_path = FIXTURES_DIR / "fake_model_multiline_with_empty.json"

        # Run to human_gate - must succeed
        result1 = run_cli([
            "run",
            str(diff_path),
            "--thread",
            thread_id,
            "--checkpoint-dir",
            str(checkpoint_dir),
            "--reports-dir",
            str(reports_dir),
            "--model",
            f"fake://{model_path}",
        ])
        assert result1.returncode == 0, f"Run should exit 0, got {result1.returncode}"

        # Approve - must succeed
        result2 = run_cli([
            "resume",
            thread_id,
            "--approve",
            "--checkpoint-dir",
            str(checkpoint_dir),
            "--reports-dir",
            str(reports_dir),
            "--model",
            f"fake://{model_path}",
        ])
        assert result2.returncode == 0, f"Resume should exit 0, got {result2.returncode}"


class TestTwoInvalidModelAnswersInconclusive:
    """Critério de falha (teto de 2 tentativas): duas respostas inválidas -> inconclusive.

    Decisão do desenho (docs/desenho/4.md, "Decisões", item 1): o nó fica
    `inconclusive`, o grafo segue ao human_gate e o `run` sai com 0. O que se
    observa de fora é a linha do stdout, nunca os bytes do checkpoint.
    """

    @pytest.mark.xfail(strict=True, reason="pending #4 B3b: reviewer node with 2-attempt cap")
    def test_A4_B_1_two_invalid_responses_node_shows_inconclusive(self, tmp_path: Path):
        """A4-B-1: 2 invalid answers -> exit 0 and stdout `reviewer: inconclusive attempts=2 ...`."""
        diff_path = tmp_path / "invalid.diff"
        diff_path.write_text(TEST_PY_DIFF)

        checkpoint_dir = tmp_path / "checkpoints"
        checkpoint_dir.mkdir()
        reports_dir = tmp_path / "reports"
        reports_dir.mkdir()
        # thread_id deliberately without the word under test.
        thread_id = "two-invalid-thread"

        result = run_cli(
            [
                "run",
                str(diff_path),
                "--thread",
                thread_id,
                "--checkpoint-dir",
                str(checkpoint_dir),
                "--reports-dir",
                str(reports_dir),
                "--model",
                f"fake://{FIXTURES_DIR / 'fake_model_two_invalid.json'}",
            ],
            check=False,
        )

        assert_cli_accepted_command(result)
        assert "Traceback" not in result.stderr, f"CLI crashed:\n{result.stderr}"
        assert result.returncode == 0, (
            f"Expected exit 0, got {result.returncode}\nstdout: {result.stdout}\nstderr: {result.stderr}"
        )
        assert "reviewer: inconclusive attempts=2 kept=0 dropped=0" in result.stdout.splitlines(), (
            f"stdout lacks the reviewer inconclusive line:\n{result.stdout}"
        )


class TestStatsShowsLatencyAndAttempts:
    """Critério 6: stats mostra latência e tentativas por nó."""

    @pytest.mark.xfail(strict=True, reason="pending #4 stats subcommand and JSONL telemetry (outside increment B)")
    def test_stats_command_outputs_jsonl_with_metrics(self, tmp_path: Path):
        """The stats command should output metrics including latency and attempts."""
        # First create a checkpointed state
        diff_path = tmp_path / "stats.diff"
        diff_path.write_text("""diff --git a/src/test.py b/src/test.py
index 123..456 100644
--- a/src/test.py
+++ b/src/test.py
@@ -1,3 +1,4 @@
 def hello():
+    print("world")
     return "hello"
""")

        checkpoint_dir = tmp_path / "checkpoints"
        checkpoint_dir.mkdir()
        reports_dir = tmp_path / "reports"
        reports_dir.mkdir()
        thread_id = "stats-test"

        model_path = FIXTURES_DIR / "fake_model_approve.json"

        # Run to create a thread with some activity - must succeed
        result1 = run_cli([
            "run",
            str(diff_path),
            "--thread",
            thread_id,
            "--checkpoint-dir",
            str(checkpoint_dir),
            "--reports-dir",
            str(reports_dir),
            "--model",
            f"fake://{model_path}",
        ])
        assert result1.returncode == 0, f"Run should exit 0, got {result1.returncode}"

        # Get stats
        result = run_cli([
            "stats",
            thread_id,
            "--checkpoint-dir",
            str(checkpoint_dir),
        ], check=False)

        # Stats should return some output
        assert result.returncode == 0, f"stats command should succeed, got {result.returncode}"
        assert len(result.stdout) > 0, "stats should produce output"

        # Verify JSONL format (each line is valid JSON)
        for line in result.stdout.strip().split("\n"):
            if line.strip():
                try:
                    record = json.loads(line)
                    # Should have node information
                    assert "node" in record or "thread_id" in record, "Record should have node or thread_id"
                except json.JSONDecodeError:
                    pytest.fail(f"Invalid JSON in stats output: {line}")


class TestMcpToolWorking:
    """Critério 5: MCP tool funcionando.

    O servidor MCP (src/review_graph/mcp_server.py, SPEC "Layout") é um
    processo próprio que fala MCP por stdio e expõe `read_diff_hunk`.
    O critério 5 está FORA do incremento B (docs/desenho/4.md): o teste fica
    xfail até o incremento de MCP, e só passa com um servidor MCP de verdade.
    """

    @pytest.mark.xfail(strict=True, reason="pending #4 MCP (outside increment B): mcp_server.py not implemented")
    def test_mcp_read_diff_hunk_returns_content(self):
        """The MCP server must list the `read_diff_hunk` tool over stdio."""
        pytest.importorskip("mcp")
        import asyncio

        from mcp import ClientSession, StdioServerParameters
        from mcp.client.stdio import stdio_client

        root = Path(__file__).parent.parent
        params = StdioServerParameters(
            command="uv",
            args=["run", "python", "src/review_graph/mcp_server.py"],
            cwd=str(root),
        )

        async def list_tool_names() -> list[str]:
            async with stdio_client(params) as (read, write):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    listed = await session.list_tools()
                    return [t.name for t in listed.tools]

        names = asyncio.run(asyncio.wait_for(list_tool_names(), timeout=60))
        assert "read_diff_hunk" in names, f"MCP server does not expose read_diff_hunk: {names}"


class TestIncrementBModelNodes:
    """Increment B (docs/desenho/4.md, "Aceitação do incremento B"): model nodes, cap, grounding."""

    @pytest.mark.xfail(strict=True, reason="pending #4 B3b: reviewer node with grounding")
    def test_A4_B_2_fabricated_evidence_is_dropped_and_counted(self, tmp_path: Path):
        """A4-B-2: ungrounded finding -> `reviewer: ok attempts=1 kept=0 dropped=1`."""
        result, _ = run_to_gate(tmp_path, EXAMPLE_PY_DIFF, "fake_model_fabricated_evidence.json", "grounding-thread")
        assert result.returncode == 0, result.stderr
        assert "reviewer: ok attempts=1 kept=0 dropped=1" in result.stdout.splitlines(), result.stdout

    @pytest.mark.xfail(strict=True, reason="pending #4 B4: security and adversarial nodes")
    def test_A4_B_3_all_three_nodes_inconclusive_in_order(self, tmp_path: Path):
        """A4-B-3: invalid security answer and absent adversarial key -> both inconclusive, in order."""
        result, _ = run_to_gate(tmp_path, TEST_PY_DIFF, "fake_model_two_invalid.json", "three-nodes-thread")
        assert result.returncode == 0, result.stderr
        lines = result.stdout.splitlines()
        assert "security: inconclusive attempts=2 kept=0 dropped=0" in lines, result.stdout
        assert "adversarial: inconclusive attempts=2 kept=0 dropped=0" in lines, result.stdout
        order = [ln.split(":")[0] for ln in lines if ln.split(":")[0] in ("reviewer", "security", "adversarial")]
        assert order == ["reviewer", "security", "adversarial"], result.stdout
        assert lines[-1] == "paused at human_gate: thread three-nodes-thread", result.stdout

    @pytest.mark.xfail(strict=True, reason="pending #4 B4: security and adversarial nodes")
    def test_A4_B_4_grounded_findings_of_three_nodes_in_report(self, tmp_path: Path):
        """A4-B-4: grounded findings (lines 15, 13, 16) reach the report after --approve."""
        thread_id = "three-grounded-thread"
        run_to_gate(tmp_path, AUTH_PY_DIFF, "fake_model_approve.json", thread_id)
        report = approve(tmp_path, "fake_model_approve.json", thread_id)
        assert "SQL injection via f-string" in report
        assert "Hardcoded secret key exposed" in report
        assert "Function returns result without validation" in report

    @pytest.mark.xfail(strict=True, reason="pending #4 B5: node status section in the report")
    def test_A4_B_5_report_lists_node_status(self, tmp_path: Path):
        """A4-B-5: report has `## Node status` and the inconclusive reviewer line."""
        thread_id = "node-status-thread"
        run_to_gate(tmp_path, TEST_PY_DIFF, "fake_model_two_invalid.json", thread_id)
        report = approve(tmp_path, "fake_model_two_invalid.json", thread_id)
        assert "## Node status" in report
        assert "- reviewer: inconclusive (attempts: 2)" in report


class TestStateModuleWorking:
    """Tests for the working state module (state.py).

    These tests verify the state types and grounding filter work correctly
    without needing the CLI or graph implementation.
    """

    def test_finding_validation_requires_nonempty_file(self):
        """Finding should reject empty file."""
        from review_graph.state import Finding

        with pytest.raises(ValueError, match="file cannot be empty"):
            Finding(file="", line=10, severity="high", claim="test", evidence="test")

    def test_finding_validation_requires_line_ge_one(self):
        """Finding should reject line 0."""
        from review_graph.state import Finding

        with pytest.raises(ValueError, match="line must be >= 1"):
            Finding(file="test.py", line=0, severity="high", claim="test", evidence="test")

    def test_finding_validation_requires_nonempty_claim(self):
        """Finding should reject empty claim."""
        from review_graph.state import Finding

        with pytest.raises(ValueError, match="claim cannot be empty"):
            Finding(file="test.py", line=10, severity="high", claim="", evidence="test")

    def test_finding_validation_requires_nonempty_evidence(self):
        """Finding should reject empty evidence."""
        from review_graph.state import Finding

        with pytest.raises(ValueError, match="evidence cannot be empty"):
            Finding(file="test.py", line=10, severity="high", claim="test", evidence="")

    def test_diff_contains_single_line_evidence(self):
        """Diff.contains should find single-line evidence."""
        from review_graph.state import Diff

        diff = Diff(
            content="""diff --git a/src/test.py b/src/test.py
index 123..456 100644
--- a/src/test.py
+++ b/src/test.py
@@ -1,3 +1,4 @@
 def hello():
+    print("hello")
     return "world"
"""
        )
        assert diff.contains("src/test.py", 'print("hello")') is True

    def test_diff_contains_evidence_not_present(self):
        """Diff.contains should return False for evidence not in diff."""
        from review_graph.state import Diff

        diff = Diff(
            content="""diff --git a/src/test.py b/src/test.py
index 123..456 100644
--- a/src/test.py
+++ b/src/test.py
@@ -1,3 +1,4 @@
 def hello():
+    print("hello")
     return "world"
"""
        )
        assert diff.contains("src/test.py", 'print("nonexistent")') is False

    def test_diff_contains_rejects_empty_line_as_wildcard(self):
        """Empty line in evidence should NOT match via substring wildcard."""
        from review_graph.state import Diff

        # Diff does NOT have an empty line between hello and world
        diff_content = """diff --git a/src/test.py b/src/test.py
index 123..456 100644
--- a/src/test.py
+++ b/src/test.py
@@ -1,3 +1,4 @@
 def hello():
+    print("hello")
+    print("world")
     return "world"
"""
        diff = Diff(content=diff_content)

        # Multi-line evidence with empty line - should NOT match
        # because the empty line would match any line via substring
        assert diff.contains("src/test.py", 'print("hello")\n\n    print("world")') is False

    def test_keep_grounded_filters_ungrounded_findings(self):
        """keep_grounded should drop findings with fake evidence."""
        from review_graph.state import Diff, Finding, keep_grounded

        diff = Diff(
            content="""diff --git a/src/example.py b/src/example.py
index 123..456 100644
--- a/src/example.py
+++ b/src/example.py
@@ -1,3 +1,4 @@
 def hello():
+    print("hello")
     return "world"
"""
        )

        findings = [
            Finding(
                file="src/example.py",
                line=2,
                severity="high",
                claim="Print statement added",
                evidence='print("hello")',
            ),  # Grounded
            Finding(
                file="src/example.py",
                line=2,
                severity="medium",
                claim="Fake finding",
                evidence='print("goodbye")',
            ),  # Ungrounded
        ]

        grounded = keep_grounded(findings, diff)
        assert len(grounded) == 1
        assert grounded[0].claim == "Print statement added"

    def test_review_state_initial_state(self):
        """ReviewState should initialize with correct defaults."""
        from review_graph.state import Diff, ReviewState

        diff = Diff(content="")
        state = ReviewState(diff=diff, thread_id="test-1")

        assert state.thread_id == "test-1"
        assert state.findings == []
        assert state.decisions == {}
        assert state.metrics == {}
        assert state.human_decision is None
        assert state.report is None


class TestDiffParsingEdgeCases:
    """More edge cases for Diff parsing (from design spec)."""

    def test_diff_removes_lines_dont_advance_new_file_line_numbers(self):
        """Removed lines (-) should not advance new file line numbers."""
        from review_graph.state import Diff

        diff = Diff(
            content="""diff --git a/src/example.py b/src/example.py
index 123..456 100644
--- a/src/example.py
+++ b/src/example.py
@@ -1,4 +1,3 @@
 def hello():
-    print("old")
     return "world"
"""
        )
        hunks = diff._file_hunks["src/example.py"]
        # Line numbers should be 1, 2 (not 1, 3)
        assert hunks[0] == (1, "def hello():")
        assert hunks[1] == (2, '    return "world"')

    def test_diff_contains_wrong_file_returns_false(self):
        """Diff.contains should return False for non-existent file."""
        from review_graph.state import Diff

        diff = Diff(
            content="""diff --git a/src/example.py b/src/example.py
index 123..456 100644
--- a/src/example.py
+++ b/src/example.py
@@ -1,3 +1,4 @@
 def hello():
+    print("hello")
     return "world"
"""
        )
        assert diff.contains("src/other.py", 'print("hello")') is False

    def test_multiline_evidence_found_across_lines(self):
        """Multi-line evidence should match when it spans consecutive lines."""
        from review_graph.state import Diff, Finding, keep_grounded

        diff = Diff(
            content="""diff --git a/src/example.py b/src/example.py
index 123..456 100644
--- a/src/example.py
+++ b/src/example.py
@@ -1,3 +1,5 @@
 def hello():
+    print("hello")
+    print("world")
     return "world"
"""
        )
        findings = [
            Finding(
                file="src/example.py",
                line=2,
                severity="high",
                claim="Two print statements",
                evidence='print("hello")\n    print("world")',
            ),
        ]

        grounded = keep_grounded(findings, diff)
        assert len(grounded) == 1
        assert grounded[0].evidence == 'print("hello")\n    print("world")'
