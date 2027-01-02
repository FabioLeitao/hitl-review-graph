"""Tests for the CLI commands: review run and review resume."""

import json
import subprocess
import tempfile
from pathlib import Path

import pytest


class TestCliRun:
    """Tests for the 'review run' command."""

    def test_run_stops_at_human_gate(self):
        """Running review with --thread should stop at human_gate and exit."""
        from review_graph.cli import run_command

        with tempfile.TemporaryDirectory() as tmpdir:
            checkpoint_dir = Path(tmpdir) / "checkpoints"
            checkpoint_dir = checkpoint_dir

            # Create a diff file
            diff_path = Path(tmpdir) / "test.diff"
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
            thread_id = "cli-test-stop"

            # Run the command
            result = run_command(
                diff_path=str(diff_path),
                thread_id=thread_id,
                checkpoint_dir=str(checkpoint_dir),
            )

            # Should exit at human_gate (return None or indicate waiting)
            assert result is None or result.get("human_decision") is None

    def test_run_creates_checkpoint(self):
        """Running review should create a checkpoint file."""
        from review_graph.cli import run_command

        with tempfile.TemporaryDirectory() as tmpdir:
            checkpoint_dir = Path(tmpdir) / "checkpoints"

            diff_path = Path(tmpdir) / "test.diff"
            diff_path.write_text("""diff --git a/src/test.py b/src/test.py
index 123..456 100644
--- a/src/test.py
+++ b/src/test.py
@@ -1,2 +1,3 @@
 def hello():
+    print("world")
     return "hello"
""")
            thread_id = "cli-test-checkpoint"

            run_command(
                diff_path=str(diff_path),
                thread_id=thread_id,
                checkpoint_dir=str(checkpoint_dir),
            )

            # Check that checkpoint database was created
            assert (checkpoint_dir / "checkpoints.db").exists()


class TestCliResume:
    """Tests for the 'review resume' command."""

    def test_resume_with_approve_generates_report(self):
        """Resuming with --approve should generate a report file."""
        from review_graph.cli import run_command

        with tempfile.TemporaryDirectory() as tmpdir:
            checkpoint_dir = Path(tmpdir) / "checkpoints"

            # First, run until human_gate
            diff_path = Path(tmpdir) / "test.diff"
            diff_path.write_text("""diff --git a/src/auth.py b/src/auth.py
index 123..456 100644
--- a/src/auth.py
+++ b/src/auth.py
@@ -10,6 +10,4 @@
     return user
""")
            thread_id = "cli-resume-approve"

            run_command(
                diff_path=str(diff_path),
                thread_id=thread_id,
                checkpoint_dir=str(checkpoint_dir),
            )

            # Now resume with approval
            result = run_command(
                thread_id=thread_id,
                checkpoint_dir=str(checkpoint_dir),
                human_decision="approve",
            )

            # Should have a report
            assert result is not None
            # Report should be in state
            assert "report" in result or result.get("human_decision") == "approve"

    def test_resume_with_reject_no_report(self):
        """Resuming with --reject should NOT generate a report."""
        from review_graph.cli import run_command

        with tempfile.TemporaryDirectory() as tmpdir:
            checkpoint_dir = Path(tmpdir) / "checkpoints"

            diff_path = Path(tmpdir) / "test.diff"
            diff_path.write_text("""diff --git a/src/test.py b/src/test.py
index 123..456 100644
--- a/src/test.py
+++ b/src/test.py
@@ -1,2 +1,3 @@
 def hello():
+    print("world")
""")
            thread_id = "cli-resume-reject"

            # Run to human_gate
            run_command(
                diff_path=str(diff_path),
                thread_id=thread_id,
                checkpoint_dir=str(checkpoint_dir),
            )

            # Resume with rejection
            result = run_command(
                thread_id=thread_id,
                checkpoint_dir=str(checkpoint_dir),
                human_decision="reject",
            )

            # Should NOT have a report
            assert result is not None
            assert result.get("report") is None

    def test_resume_persists_in_state(self):
        """Human decision should be persisted in the checkpointed state."""
        from review_graph.cli import run_command

        with tempfile.TemporaryDirectory() as tmpdir:
            checkpoint_dir = Path(tmpdir) / "checkpoints"

            diff_path = Path(tmpdir) / "test.diff"
            diff_path.write_text("""diff --git a/src/test.py b/src/test.py
--- a/src/test.py
+++ b/src/test.py
@@ -1,2 +1,3 @@
""")
            thread_id = "cli-resume-persist"

            # Run to human_gate
            run_command(
                diff_path=str(diff_path),
                thread_id=thread_id,
                checkpoint_dir=str(checkpoint_dir),
            )

            # Resume with approve
            run_command(
                thread_id=thread_id,
                checkpoint_dir=str(checkpoint_dir),
                human_decision="approve",
            )

            # Check state was updated
            type("Saver", (), {"get_tuple": lambda self, key: None})()
            # The checkpoint should have the human_decision persisted


class TestCliIntegration:
    """End-to-end integration tests for CLI."""

    def test_full_workflow_run_then_resume(self):
        """Full workflow: run stops at human_gate, resume with approval completes."""
        from review_graph.cli import run_command

        with tempfile.TemporaryDirectory() as tmpdir:
            checkpoint_dir = Path(tmpdir) / "checkpoints"

            diff_path = Path(tmpdir) / "workflow.diff"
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
            thread_id = "workflow-test"

            # Step 1: Run stops at human_gate
            result1 = run_command(
                diff_path=str(diff_path),
                thread_id=thread_id,
                checkpoint_dir=str(checkpoint_dir),
            )
            assert result1 is not None
            # Should be waiting for human decision
            # (implementation detail: graph returns state with human_decision=None)

            # Step 2: Resume with approval
            result2 = run_command(
                thread_id=thread_id,
                checkpoint_dir=str(checkpoint_dir),
                human_decision="approve",
            )

            # Step 3: Verify report was generated
            assert result2 is not None
            assert result2.get("report") is not None
            assert len(result2["report"]) > 0

    def test_ungrounded_findings_not_in_report(self):
        """Findings with fake evidence should not appear in the final report."""
        from review_graph.cli import run_command

        with tempfile.TemporaryDirectory() as tmpdir:
            checkpoint_dir = Path(tmpdir) / "checkpoints"

            # Diff with a print statement
            diff_path = Path(tmpdir) / "test.diff"
            diff_path.write_text("""diff --git a/src/test.py b/src/test.py
index 123..456 100644
--- a/src/test.py
+++ b/src/test.py
@@ -1,3 +1,4 @@
 def hello():
+    print("hello")
     return "world"
""")
            thread_id = "ungrounded-test"

            # Run to human_gate
            run_command(
                diff_path=str(diff_path),
                thread_id=thread_id,
                checkpoint_dir=str(checkpoint_dir),
            )

            # Resume with approval
            result = run_command(
                thread_id=thread_id,
                checkpoint_dir=str(checkpoint_dir),
                human_decision="approve",
            )

            # Report should NOT contain fake findings
            assert result is not None, "resume with approve should return result"
            report = result.get("report", "")
            assert "fake" not in report.lower()
            assert "invented" not in report.lower()


class TestCliContract:
    """Tests for the CLI contract from docs/desenho/4.md."""

    def test_entry_point_exists_in_pyproject(self):
        """The review entry point must be defined in pyproject.toml."""
        import tomllib

        pyproject_path = Path(__file__).parent.parent / "pyproject.toml"
        with open(pyproject_path, "rb") as f:
            config = tomllib.load(f)

        assert "project" in config
        assert "scripts" in config["project"]
        assert "review" in config["project"]["scripts"]
        assert config["project"]["scripts"]["review"] == "review_graph.cli:main"

    def test_D4_B2_1_model_is_optional(self, tmp_path: Path):
        """The CLI service keeps the current behavior without a model."""
        from review_graph.cli import run_command

        diff_path = tmp_path / "test.diff"
        diff_path.write_text("diff --git a/a.py b/a.py\n")
        result = run_command(
            diff_path=str(diff_path),
            thread_id="b2-optional",
            checkpoint_dir=str(tmp_path / "checkpoints"),
            model=None,
        )

        assert result is None or result.get("human_decision") is None

    def test_D4_B2_2_rejects_missing_fake_model(self, tmp_path: Path):
        result = subprocess.run(
            [
                "uv",
                "run",
                "review",
                "run",
                str(tmp_path / "test.diff"),
                "--thread",
                "b2-invalid",
                "--model",
                f"fake://{tmp_path / 'missing.json'}",
            ],
            capture_output=True,
            text=True,
            cwd=Path(__file__).parent.parent,
        )

        assert result.returncode == 1
        assert "review:" in result.stderr
        assert "Traceback" not in result.stderr

    def test_D4_B2_3_valid_fake_model_pauses_at_human_gate(self, tmp_path: Path):
        diff_path = tmp_path / "test.diff"
        diff_path.write_text("diff --git a/a.py b/a.py\n")
        model_path = tmp_path / "model.json"
        model_path.write_text(json.dumps({"responses": {}}))

        result = subprocess.run(
            [
                "uv",
                "run",
                "review",
                "run",
                str(diff_path),
                "--thread",
                "b2-valid",
                "--model",
                f"fake://{model_path}",
                "--checkpoint-dir",
                str(tmp_path / "checkpoints"),
            ],
            capture_output=True,
            text=True,
            cwd=Path(__file__).parent.parent,
        )

        assert result.returncode == 0
        assert result.stdout == (
            "reviewer: inconclusive attempts=2 kept=0 dropped=0\n"
            "security: inconclusive attempts=2 kept=0 dropped=0\n"
            "adversarial: inconclusive attempts=2 kept=0 dropped=0\n"
            "paused at human_gate: thread b2-valid\n"
        )

    def test_checkpoint_dir_flag_override(self):
        """--checkpoint-dir overrides HITL_CHECKPOINT_DIR and defaults."""

        from review_graph.cli import run_command

        with tempfile.TemporaryDirectory() as tmpdir:
            custom_dir = Path(tmpdir) / "custom_checkpoints"
            custom_dir.mkdir()

            diff_path = Path(tmpdir) / "test.diff"
            diff_path.write_text("""diff --git a/src/test.py b/src/test.py
index 123..456 100644
--- a/src/test.py
+++ b/src/test.py
@@ -1,2 +1,3 @@
def hello():
+    print("world")
""")

            thread_id = "checkpoint-dir-test"

            # Run with custom checkpoint-dir
            run_command(
                diff_path=str(diff_path),
                thread_id=thread_id,
                checkpoint_dir=str(custom_dir),
            )

            # Verify checkpoint was created in custom location
            assert (custom_dir / "checkpoints.db").exists()

    def test_reports_dir_flag_override(self):
        """--reports-dir overrides HITL_REPORTS_DIR and defaults."""
        from review_graph.cli import run_command

        with tempfile.TemporaryDirectory() as tmpdir:
            tmpdir = Path(tmpdir)
            custom_reports = tmpdir / "custom_reports"
            custom_reports.mkdir()

            diff_path = tmpdir / "test.diff"
            diff_path.write_text("""diff --git a/src/test.py b/src/test.py
index 123..456 100644
--- a/src/test.py
+++ b/src/test.py
@@ -1,2 +1,3 @@
def hello():
+    print("world")
""")
            thread_id = "reports-dir-test"

            # First run - pauses at human_gate
            run_command(
                diff_path=str(diff_path),
                thread_id=thread_id,
                checkpoint_dir=str(tmpdir / "checkpoints"),
                reports_dir=str(custom_reports),
            )

            # Resume with approval
            run_command(
                thread_id=thread_id,
                checkpoint_dir=str(tmpdir / "checkpoints"),
                reports_dir=str(custom_reports),
                human_decision="approve",
            )

            # Verify report was created in custom location
            report_file = custom_reports / f"{thread_id}.md"
            assert report_file.exists()

    def test_exit_0_on_human_gate_pause(self, tmp_path: Path):
        """Exit code 0 when run pauses at human_gate."""
        # Create a diff file
        diff_path = tmp_path / "test.diff"
        diff_path.write_text("""diff --git a/src/test.py b/src/test.py
index 123..456 100644
--- a/src/test.py
+++ b/src/test.py
@@ -1,2 +1,3 @@
def hello():
+    print("world")
""")

        result = subprocess.run(
            [
                "uv",
                "run",
                "python",
                "src/review_graph/cli.py",
                "run",
                str(diff_path),
                "--thread",
                "exit-test-pause",
                "--checkpoint-dir",
                str(tmp_path / "checkpoints"),
            ],
            capture_output=True,
            text=True,
            cwd=Path(__file__).parent.parent,
        )
        assert result.returncode == 0, f"Expected exit 0, got {result.returncode}"

    def test_exit_0_on_successful_resume(self, tmp_path: Path):
        """Exit code 0 on successful resume with --approve."""
        # Create a diff file
        diff_path = tmp_path / "test.diff"
        diff_path.write_text("""diff --git a/src/test.py b/src/test.py
index 123..456 100644
--- a/src/test.py
+++ b/src/test.py
@@ -1,2 +1,3 @@
def hello():
+    print("world")
""")

        # First create a checkpoint
        subprocess.run(
            [
                "uv",
                "run",
                "python",
                "src/review_graph/cli.py",
                "run",
                str(diff_path),
                "--thread",
                "exit-test-resume",
                "--checkpoint-dir",
                str(tmp_path / "checkpoints"),
            ],
            capture_output=True,
            cwd=Path(__file__).parent.parent,
        )

        # Then resume
        result = subprocess.run(
            [
                "uv",
                "run",
                "python",
                "src/review_graph/cli.py",
                "resume",
                "exit-test-resume",
                "--approve",
                "--checkpoint-dir",
                str(tmp_path / "checkpoints"),
            ],
            capture_output=True,
            text=True,
            cwd=Path(__file__).parent.parent,
        )
        assert result.returncode == 0, f"Expected exit 0, got {result.returncode}"

    def test_exit_1_on_missing_diff_file(self, tmp_path: Path):
        """Exit code 1 when diff file is missing."""
        result = subprocess.run(
            [
                "uv",
                "run",
                "python",
                "src/review_graph/cli.py",
                "run",
                str(tmp_path / "nonexistent.diff"),
                "--thread",
                "exit-test-missing",
                "--checkpoint-dir",
                str(tmp_path / "checkpoints"),
            ],
            capture_output=True,
            text=True,
            cwd=Path(__file__).parent.parent,
        )
        assert result.returncode == 1, f"Expected exit 1, got {result.returncode}"
        assert "review:" in result.stderr.lower() or "review:" in result.stdout.lower()

    def test_exit_1_on_resume_without_approve_or_reject(self, tmp_path: Path):
        """Exit code 1 when resume is called without --approve or --reject."""
        result = subprocess.run(
            [
                "uv",
                "run",
                "python",
                "src/review_graph/cli.py",
                "resume",
                "some-thread-id",
                "--checkpoint-dir",
                str(tmp_path / "checkpoints"),
            ],
            capture_output=True,
            text=True,
            cwd=Path(__file__).parent.parent,
        )
        assert result.returncode == 1, f"Expected exit 1, got {result.returncode}"
        assert "review:" in result.stderr.lower()

    def test_exit_1_on_resume_with_both_decisions(self, tmp_path: Path):
        """Exit code 1 when resume receives both decisions."""
        result = subprocess.run(
            [
                "uv",
                "run",
                "python",
                "src/review_graph/cli.py",
                "resume",
                "some-thread-id",
                "--approve",
                "--reject",
                "--checkpoint-dir",
                str(tmp_path / "checkpoints"),
            ],
            capture_output=True,
            text=True,
            cwd=Path(__file__).parent.parent,
        )
        assert result.returncode == 1
        assert "review:" in result.stderr.lower()

    def test_exit_1_on_resume_with_unknown_thread(self, tmp_path: Path):
        """Unknown threads produce a concise validation error."""
        result = subprocess.run(
            [
                "uv",
                "run",
                "python",
                "src/review_graph/cli.py",
                "resume",
                "unknown-thread",
                "--approve",
                "--checkpoint-dir",
                str(tmp_path / "checkpoints"),
            ],
            capture_output=True,
            text=True,
            cwd=Path(__file__).parent.parent,
        )
        assert result.returncode == 1
        assert "review:" in result.stderr.lower()
        assert "traceback" not in result.stderr.lower()

    def test_no_traceback_on_validation_error(self, tmp_path: Path):
        """Validation errors should have short message, no traceback."""
        result = subprocess.run(
            [
                "uv",
                "run",
                "python",
                "src/review_graph/cli.py",
                "run",
                str(tmp_path / "nonexistent.diff"),
                "--thread",
                "traceback-test",
                "--checkpoint-dir",
                str(tmp_path / "checkpoints"),
            ],
            capture_output=True,
            text=True,
            cwd=Path(__file__).parent.parent,
        )
        assert "Traceback" not in result.stderr, "Should not have traceback in error output"


class TestThreadIdValidation:
    """Tests for thread_id validation (S5)."""

    def test_valid_thread_id(self, tmp_path: Path):
        """Valid thread_id should be accepted."""
        from review_graph.cli import validate_thread_id

        # Should not raise
        validate_thread_id("valid-thread")
        validate_thread_id("valid.thread")
        validate_thread_id("valid_thread")
        validate_thread_id("thread123")
        validate_thread_id("a")

    def test_invalid_thread_id_contains_double_dot(self, tmp_path: Path):
        """Thread ID containing '..' should be rejected with exit 2."""
        result = subprocess.run(
            [
                "uv",
                "run",
                "python",
                "src/review_graph/cli.py",
                "run",
                str(tmp_path / "test.diff"),
                "--thread",
                "../../x",
                "--checkpoint-dir",
                str(tmp_path / "checkpoints"),
            ],
            capture_output=True,
            text=True,
            cwd=Path(__file__).parent.parent,
        )
        assert result.returncode == 1, f"Expected exit 1, got {result.returncode}"
        assert "review: invalid thread_id" in result.stderr
        assert ".." in result.stderr

    def test_invalid_thread_id_special_chars(self, tmp_path: Path):
        """Thread ID with special characters should be rejected."""
        result = subprocess.run(
            [
                "uv",
                "run",
                "python",
                "src/review_graph/cli.py",
                "run",
                str(tmp_path / "test.diff"),
                "--thread",
                "invalid@thread",
                "--checkpoint-dir",
                str(tmp_path / "checkpoints"),
            ],
            capture_output=True,
            text=True,
            cwd=Path(__file__).parent.parent,
        )
        assert result.returncode == 1
        assert "review: invalid thread_id" in result.stderr

    def test_thread_id_validation_before_checkpoint_access(self, tmp_path: Path):
        """Thread ID validation should happen before touching checkpoints/reports."""
        # Create a thread with invalid name - should fail before creating any files
        result = subprocess.run(
            [
                "uv",
                "run",
                "python",
                "src/review_graph/cli.py",
                "run",
                str(tmp_path / "test.diff"),
                "--thread",
                "../../x",
                "--checkpoint-dir",
                str(tmp_path / "checkpoints"),
                "--reports-dir",
                str(tmp_path / "reports"),
            ],
            capture_output=True,
            text=True,
            cwd=Path(__file__).parent.parent,
        )
        assert result.returncode == 1
        # Should not have created checkpoint or report directories
        assert not (tmp_path / "checkpoints").exists()
        assert not (tmp_path / "reports").exists()


# ---------------------------------------------------------------- I3

ROOT = Path(__file__).parent.parent
VULNERABLE_DIFF = ROOT / "examples" / "vulnerable.diff"
QUICKSTART = ROOT / "examples" / "fake_model_quickstart.json"
NODES = ("reviewer", "security", "adversarial")
NODE_EVENT_KEYS = {
    "response_shape",
    "response_len",
    "reason",
    "served_model",
    "schema",
    "event",
    "thread_id",
    "node",
    "model",
    "attempts",
    "latency_ms",
    "tokens",
    "result",
    "kept",
    "dropped",
    "reanchored",
    "dropped_findings",
    "mcp_tool_calls",
}
SHA = "a" * 40


def _fixed_now():
    from datetime import UTC, datetime

    return datetime(2026, 12, 8, 16, 30, tzinfo=UTC)


class _Thread:
    """A thread laid out as the PA would: diff, checkpoint dir and reports dir."""

    def __init__(self, base: Path, thread_id: str) -> None:
        self.id = thread_id
        self.ckpt = base / "checkpoints"
        self.reports = base / "reports"
        self.diff = VULNERABLE_DIFF

    def dirs(self) -> list[str]:
        return ["--checkpoint-dir", str(self.ckpt), "--reports-dir", str(self.reports)]

    @property
    def jsonl(self) -> Path:
        return self.reports / f"{self.id}.jsonl"

    @property
    def md(self) -> Path:
        return self.reports / f"{self.id}.md"

    @property
    def db(self) -> Path:
        return self.ckpt / "checkpoints.db"

    def events(self) -> list[dict]:
        return [json.loads(line) for line in self.jsonl.read_text().splitlines() if line]

    def run(self, diff_path: str | None = None):
        from review_graph.cli import run_command
        from review_graph.model import load_provider

        return run_command(
            diff_path=diff_path or str(self.diff),
            thread_id=self.id,
            checkpoint_dir=str(self.ckpt),
            reports_dir=str(self.reports),
            model=load_provider(f"fake://{QUICKSTART}"),
        )

    def resume(self, decision: str, by: str | None = None, sha: str | None = None):
        from review_graph.cli import run_command
        from review_graph.model import load_provider

        return run_command(
            thread_id=self.id,
            checkpoint_dir=str(self.ckpt),
            reports_dir=str(self.reports),
            human_decision=decision,
            model=load_provider(f"fake://{QUICKSTART}"),
            by=by,
            sha=sha,
            now=_fixed_now,
        )


def _main(argv: list[str]) -> int:
    from review_graph.cli import main

    return main(argv)


class TestI3Guards:
    """D-I3-1, D-I3-2, D-I3-3 e D-I3-5 [guarda]."""

    def test_D_I3_1_pr_sha_thread_creates_checkpoint(self, tmp_path: Path):
        t = _Thread(tmp_path, "pr1-a1b2c3d4")
        t.run()
        assert t.db.is_file()

    def test_D_I3_2_traversal_thread_is_refused(self, tmp_path: Path, capsys):
        t = _Thread(tmp_path, "pr1/../malicious")
        assert _main(["run", str(t.diff), "--thread", t.id, *t.dirs()]) == 1
        assert not t.ckpt.exists() and not t.reports.exists()

    def test_D_I3_3_reject_writes_no_report(self, tmp_path: Path):
        t = _Thread(tmp_path, "pr1-b2c3d4e5")
        t.run()
        t.resume("reject")
        assert not t.md.exists()

    def test_D_I3_5_pr_thread_is_valid(self):
        from review_graph.cli import validate_thread_id

        validate_thread_id("pr123-xyz789ab")


class TestI3Telemetry:
    """D-I3-4, D-I3-6 e D-I3-14 (parte do .jsonl)."""

    def test_D_I3_4_and_D_I3_14_node_events_schema_1(self, tmp_path: Path):
        t = _Thread(tmp_path, "pr2-a1b2c3d4")
        t.run()

        events = t.events()
        assert [e["node"] for e in events] == list(NODES)
        for e in events:
            assert set(e) == NODE_EVENT_KEYS, e
            assert e["schema"] == 1 and e["event"] == "node"
            assert e["thread_id"] == t.id
            for key in ("reanchored", "dropped_findings", "mcp_tool_calls"):
                assert isinstance(e[key], list), (key, e)
        by_node = {e["node"]: e for e in events}
        assert len(by_node["reviewer"]["mcp_tool_calls"]) == 1
        assert by_node["security"]["mcp_tool_calls"] == []
        assert by_node["adversarial"]["mcp_tool_calls"] == []

    def test_D_I3_6_stats_lists_only_node_events(self, tmp_path: Path, capsys):
        reports = tmp_path / "reports"
        reports.mkdir()
        lines = [
            {
                "schema": 1,
                "event": "node",
                "thread_id": "s",
                "node": n,
                "attempts": 1,
                "latency_ms": 10 * i,
                "tokens": 5 if n == "reviewer" else None,
                "result": "ok",
            }
            for i, n in enumerate(NODES, start=1)
        ]
        lines.append(
            {
                "schema": 1,
                "event": "human_decision",
                "thread_id": "s",
                "node": "human_gate",
                "decision": "approve",
                "by": None,
                "sha": None,
                "ts": "2026-12-08T16:30:00Z",
            }
        )
        (reports / "s.jsonl").write_text("".join(json.dumps(x) + "\n" for x in lines))

        assert _main(["stats", "s", "--reports-dir", str(reports)]) == 0

        out = capsys.readouterr().out
        assert out == (
            "node\tattempts\tlatency_ms\ttokens\tresult\n"
            "reviewer\t1\t10\t5\tok\n"
            "security\t1\t20\t\tok\n"
            "adversarial\t1\t30\t\tok\n"
        )

    def test_D_I3_6_old_lines_without_event_are_nodes(self, tmp_path: Path, capsys):
        reports = tmp_path / "reports"
        reports.mkdir()
        old = [
            {
                "thread_id": "o",
                "node": n,
                "attempts": 2,
                "latency_ms": 1,
                "tokens": None,
                "result": "inconclusive",
            }
            for n in NODES
        ]
        (reports / "o.jsonl").write_text("".join(json.dumps(x) + "\n" for x in old))

        assert _main(["stats", "o", "--reports-dir", str(reports)]) == 0

        rows = capsys.readouterr().out.splitlines()[1:]
        assert [r.split("\t")[0] for r in rows] == list(NODES)


class TestI3Decision:
    """D-I3-18 a D-I3-21."""

    @pytest.mark.parametrize(
        ("decision", "by", "sha"), [("approve", "op", SHA), ("reject", None, None)]
    )
    def test_D_I3_18_human_decision_event(self, tmp_path: Path, decision, by, sha):
        t = _Thread(tmp_path, f"pr3-{decision[:8]}")
        t.run()
        t.resume(decision, by=by, sha=sha)

        assert t.events()[-1] == {
            "schema": 1,
            "event": "human_decision",
            "thread_id": t.id,
            "node": "human_gate",
            "decision": decision,
            "by": by,
            "sha": sha,
            "ts": "2026-12-08T16:30:00Z",
        }
        assert [e["event"] for e in t.events()].count("human_decision") == 1

    def test_D_I3_19_resume_of_decided_thread_is_refused(self, tmp_path: Path, capsys):
        t = _Thread(tmp_path, "pr4-a1b2c3d4")
        t.run()
        t.resume("approve")
        jsonl, md = t.jsonl.read_bytes(), t.md.read_bytes()
        capsys.readouterr()

        code = _main(["resume", t.id, "--reject", *t.dirs(), "--model", f"fake://{QUICKSTART}"])

        assert code == 1
        assert f"review: thread {t.id} is not waiting at human_gate" in capsys.readouterr().err
        assert t.jsonl.read_bytes() == jsonl
        assert t.md.read_bytes() == md

    @pytest.mark.parametrize("state", ["paused", "decided"])
    def test_D_I3_20_run_on_existing_thread_is_refused(self, tmp_path: Path, capsys, state):
        t = _Thread(tmp_path, f"pr5-{state}")
        t.run()
        if state == "decided":
            t.resume("approve")
        jsonl = t.jsonl.read_bytes()
        capsys.readouterr()

        code = _main(
            ["run", str(t.diff), "--thread", t.id, *t.dirs(), "--model", f"fake://{QUICKSTART}"]
        )

        assert code == 1
        assert f"review: thread {t.id} already exists" in capsys.readouterr().err
        assert t.jsonl.read_bytes() == jsonl

    def test_D_I3_20_bad_provider_creates_nothing(self, tmp_path: Path, monkeypatch):
        monkeypatch.setenv("REVIEW_BASE_URL", "http://127.0.0.1:9")
        monkeypatch.setenv("REVIEW_MODEL", "m")
        monkeypatch.delenv("REVIEW_API_KEY", raising=False)
        t = _Thread(tmp_path, "pr6-a1b2c3d4")

        code = _main(["run", str(t.diff), "--thread", t.id, *t.dirs(), "--model", "openai://x"])

        assert code == 1
        assert not t.ckpt.exists()

    def test_D_I3_20_resume_unknown_thread_creates_nothing(self, tmp_path: Path, capsys):
        t = _Thread(tmp_path, "pr7-a1b2c3d4")

        code = _main(["resume", t.id, "--approve", *t.dirs()])

        assert code == 1
        assert f"review: unknown thread: {t.id}" in capsys.readouterr().err
        assert not t.ckpt.exists()

    @pytest.mark.parametrize(
        ("flag", "value", "message"),
        [
            ("--by", "", "review: invalid --by"),
            ("--by", "x" * 201, "review: invalid --by"),
            ("--by", "a\nb", "review: invalid --by"),
            ("--by", "a\x7fb", "review: invalid --by"),
            ("--sha", "a" * 39, "review: invalid --sha"),
            ("--sha", "a" * 41, "review: invalid --sha"),
            ("--sha", "A" * 40, "review: invalid --sha"),
        ],
    )
    def test_D_I3_21_invalid_by_or_sha_is_refused(
        self, tmp_path: Path, capsys, flag, value, message
    ):
        t = _Thread(tmp_path, "pr8-a1b2c3d4")
        t.run()
        jsonl, db = t.jsonl.read_bytes(), t.db.read_bytes()
        capsys.readouterr()

        code = _main(["resume", t.id, "--approve", f"{flag}={value}", *t.dirs()])

        assert code == 1
        assert message in capsys.readouterr().err
        assert t.jsonl.read_bytes() == jsonl
        assert t.db.read_bytes() == db
        # Still waiting at the gate: a valid resume goes through.
        assert _main(["resume", t.id, "--approve", *t.dirs()]) == 0

    @pytest.mark.parametrize(("flag", "value"), [("--by", "x" * 200), ("--sha", "0123456789" * 4)])
    def test_D_I3_21_valid_by_or_sha_is_accepted(self, tmp_path: Path, flag, value):
        t = _Thread(tmp_path, "pr9-a1b2c3d4")
        t.run()

        code = _main(["resume", t.id, "--approve", f"{flag}={value}", *t.dirs()])

        assert code == 0
        key = flag.removeprefix("--")
        assert t.events()[-1][key] == value


class TestI3Checkpoint:
    """D-I3-22: allowlist explícita do msgpack (ADR-011)."""

    @pytest.mark.parametrize("strict", [True, False])
    def test_D_I3_22_resume_without_deserialization_warnings(self, tmp_path: Path, strict):
        import os

        env = os.environ.copy()
        env.pop("LANGGRAPH_STRICT_MSGPACK", None)
        if strict:
            env["LANGGRAPH_STRICT_MSGPACK"] = "true"
        dirs = ["--checkpoint-dir", str(tmp_path / "c"), "--reports-dir", str(tmp_path / "r")]
        model = ["--model", f"fake://{QUICKSTART}"]
        base = ["uv", "run", "python", "src/review_graph/cli.py"]

        steps = [
            [*base, "run", str(VULNERABLE_DIFF), "--thread", "qs", *dirs, *model],
            [*base, "resume", "qs", "--approve", *dirs, *model],
        ]
        for argv in steps:
            proc = subprocess.run(argv, capture_output=True, text=True, cwd=ROOT, env=env)
            assert proc.returncode == 0, proc.stderr
            assert "Blocked deserialization" not in proc.stderr
            assert "Deserializing unregistered type" not in proc.stderr

        report = (tmp_path / "r" / "qs.md").read_text()
        files = [line for line in report.splitlines() if line.startswith("File: ")]
        assert sorted(files) == [
            "File: src/auth.py:14",
            "File: src/auth.py:16",
            "File: src/auth.py:17",
        ]

    def test_open_saver_allows_only_state_types(self, tmp_path: Path):
        """Item 6 e D-I4-20: one opening point, and the allowlist blocks other types."""
        from dataclasses import dataclass

        from review_graph.cli import open_saver
        from review_graph.state import Diff, Finding

        @dataclass
        class Outro:
            x: int

        finding = Finding(file="a.py", line=1, severity="low", claim="c", evidence="ev")
        with open_saver(str(tmp_path / "checkpoints.db")) as saver:
            serde = saver.serde
            blocked = serde.loads_typed(serde.dumps_typed(Outro(1)))
            diff = serde.loads_typed(serde.dumps_typed(Diff(content="x")))
            kept = serde.loads_typed(serde.dumps_typed(finding))

        assert type(blocked) is dict and blocked == {"x": 1}, blocked
        assert type(diff) is Diff and diff == Diff(content="x")
        assert type(kept) is Finding and kept == finding


class TestI3CheckAll:
    """D-I3-23: scripts/check-all.sh com um uv falso no PATH."""

    def _run(self, tmp_path: Path, format_exit: int) -> tuple[subprocess.CompletedProcess, str]:
        import os

        bin_dir = tmp_path / "bin"
        bin_dir.mkdir()
        log = tmp_path / "uv.log"
        fake_uv = bin_dir / "uv"
        fake_uv.write_text(
            "#!/bin/sh\n"
            'echo "$*" >> "$UV_LOG"\n'
            'case "$*" in *"ruff format"*) exit "$FAKE_FORMAT_EXIT";; esac\n'
            "exit 0\n"
        )
        fake_uv.chmod(0o755)
        env = os.environ.copy()
        env["PATH"] = f"{bin_dir}:{env['PATH']}"
        env["UV_LOG"] = str(log)
        env["FAKE_FORMAT_EXIT"] = str(format_exit)
        proc = subprocess.run(
            ["bash", "scripts/check-all.sh"], capture_output=True, text=True, cwd=ROOT, env=env
        )
        return proc, log.read_text() if log.exists() else ""

    def test_D_I3_23_success_prints_exit_0(self, tmp_path: Path):
        proc, calls = self._run(tmp_path, 0)

        assert proc.returncode == 0, proc.stderr
        assert proc.stdout.splitlines()[-1] == "CHECK_ALL_EXIT=0"
        assert [c.split()[:3] for c in calls.splitlines()] == [
            ["sync", "--frozen"],
            ["run", "ruff", "check"],
            ["run", "ruff", "format"],
            ["run", "python", "scripts/check_sdist.py"],
            ["run", "pytest", "-q"],
        ]

    def test_D_I3_23_failure_stops_and_prints_code(self, tmp_path: Path):
        proc, calls = self._run(tmp_path, 3)

        assert proc.returncode == 3
        assert proc.stdout.splitlines()[-1] == "CHECK_ALL_EXIT=3"
        assert "pytest" not in calls


# ---------------------------------------------------------------- I4


class TestI4Isolation:
    """D-I4-1: a suíte não escreve no $HOME (docs/desenho/I4.md, item 0)."""

    def test_D_I4_1_hitl_dirs_point_inside_pytest_tmp(self, tmp_path_factory):
        import os

        base = tmp_path_factory.getbasetemp().resolve()
        for var in ("HITL_REPORTS_DIR", "HITL_CHECKPOINT_DIR"):
            assert var in os.environ, var
            assert Path(os.environ[var]).resolve().is_relative_to(base), (var, os.environ[var])


def _skip_if_root():
    import os

    if os.geteuid() == 0:
        pytest.skip("root ignora as permissões de arquivo (os.access sempre diz sim)")


class TestI4ReadDiff:
    """D-I4-13 e D-I4-14: leitura do diff antes de criar qualquer coisa (I4.2, I4.7)."""

    @pytest.mark.parametrize("case", ["missing", "directory", "latin1", "unreadable"])
    def test_D_I4_13_bad_diff_exits_1_and_creates_nothing(self, tmp_path: Path, capfd, case):
        if case == "unreadable":
            _skip_if_root()
        diff = tmp_path / "input.diff"
        message = {
            "missing": "review: diff file not found: ",
            "directory": "review: diff is a directory: ",
            "latin1": "review: diff is not valid UTF-8: ",
            "unreadable": "review: cannot read diff: ",
        }[case]
        if case == "directory":
            diff.mkdir()
        elif case == "latin1":
            diff.write_bytes(b"--- a/x.py\n+++ b/x.py\n@@ -0,0 +1,1 @@\n+name = 'caf\xe9'\n")
        elif case == "unreadable":
            diff.write_text("--- a/x.py\n+++ b/x.py\n@@ -0,0 +1,1 @@\n+x = 1\n")
            diff.chmod(0o000)
        t = _Thread(tmp_path, "pr31-a1b2c3d4")
        try:
            code = _main(
                ["run", str(diff), "--thread", t.id, *t.dirs(), "--model", f"fake://{QUICKSTART}"]
            )
            err = capfd.readouterr().err
            assert code == 1, err
            assert f"{message}{diff}" in err, err
            assert "Traceback" not in err
            created = list(tmp_path.rglob("*"))
            assert created == ([] if case == "missing" else [diff]), created
        finally:
            if case == "unreadable":
                diff.chmod(0o600)

    def test_D_I4_14_utf8_diff_with_accents_runs(self, tmp_path: Path, capfd):
        """D-I4-14 [guarda]; capfd because the MCP client needs a real stderr fd."""
        diff = tmp_path / "acentos.diff"
        diff.write_text(
            "--- a/src/auth.py\n+++ b/src/auth.py\n@@ -0,0 +1,1 @@\n+# ação\n", encoding="utf-8"
        )
        t = _Thread(tmp_path, "pr31-c0ffee00")

        code = _main(
            ["run", str(diff), "--thread", t.id, *t.dirs(), "--model", f"fake://{QUICKSTART}"]
        )

        assert code == 0, capfd.readouterr().err
        assert f"paused at human_gate: thread {t.id}" in capfd.readouterr().out


def _node_line(thread: str, node: str) -> str:
    event = {"schema": 1, "event": "node", "thread_id": thread, "node": node, "attempts": 1}
    return json.dumps({**event, "latency_ms": 5, "tokens": None, "result": "ok"})


class TestI4Stats:
    """D-I4-21 a D-I4-23: leitor único e tolerante do .jsonl (I4.8)."""

    def test_D_I4_21_stats_ignores_invalid_lines(self, tmp_path: Path, capfd):
        reports = tmp_path / "reports"
        reports.mkdir()
        lines = [_node_line("t", "reviewer"), "[1]", '"x"', "{cortado", "null"]
        (reports / "t.jsonl").write_text("\n".join(lines) + "\n")

        code = _main(["stats", "t", "--reports-dir", str(reports)])

        out, err = capfd.readouterr()
        assert code == 0, err
        assert out == "node\tattempts\tlatency_ms\ttokens\tresult\nreviewer\t1\t5\t\tok\n"
        assert "review: ignored 4 invalid line(s) in t.jsonl" in err

    def test_D_I4_22_stats_with_only_invalid_lines(self, tmp_path: Path, capfd):
        reports = tmp_path / "reports"
        reports.mkdir()
        (reports / "t.jsonl").write_text("[1]\n{cortado\nnull\n")

        code = _main(["stats", "t", "--reports-dir", str(reports)])

        err = capfd.readouterr().err
        assert code == 1
        assert "review: no stats for thread t" in err
        assert "Traceback" not in err

    def test_D_I4_23_read_events_skips_blank_lines_in_order(self, tmp_path: Path):
        from review_graph.cli import read_events

        path = tmp_path / "t.jsonl"
        path.write_text('{"n": 1}\n\n   \n[2]\n{"n": 3}\n{bad\n{"n": 2}')

        events, ignored = read_events(path)

        assert events == [{"n": 1}, {"n": 3}, {"n": 2}]
        assert ignored == 2


def _decision_line(thread: str, decision: str = "approve") -> str:
    event = {"schema": 1, "event": "human_decision", "thread_id": thread, "node": "human_gate"}
    return json.dumps({**event, "decision": decision, "by": None, "sha": None, "ts": "x"})


class TestI4EvidenceIdentity:
    """D-I4-10 a D-I4-12: a evidência também identifica a thread (I4.6, ADR-014)."""

    @pytest.mark.parametrize("left", ["jsonl", "md"])
    def test_D_I4_10_run_refuses_thread_with_evidence(self, tmp_path: Path, capfd, left):
        t = _Thread(tmp_path, "pr30-a1b2c3d4")
        t.reports.mkdir()
        path = t.jsonl if left == "jsonl" else t.md
        path.write_text(_node_line(t.id, "reviewer") + "\n")
        before = path.read_bytes()

        code = _main(
            ["run", str(t.diff), "--thread", t.id, *t.dirs(), "--model", f"fake://{QUICKSTART}"]
        )

        assert code == 1
        assert f"review: thread {t.id} already exists" in capfd.readouterr().err
        assert path.read_bytes() == before
        assert not t.ckpt.exists()

    def test_D_I4_11_resume_refuses_waiting_thread_with_verdict(self, tmp_path: Path, capfd):
        from review_graph.cli import thread_status

        t = _Thread(tmp_path, "pr30-b2c3d4e5")
        t.run()
        with t.jsonl.open("a") as f:
            f.write(_decision_line(t.id) + "\n")
        before = t.jsonl.read_bytes()

        code = _main(["resume", t.id, "--approve", *t.dirs()])

        assert code == 1
        assert f"review: thread {t.id} is not waiting at human_gate" in capfd.readouterr().err
        assert thread_status(t.id, str(t.ckpt)) == "waiting"
        assert t.jsonl.read_bytes() == before
        assert not t.md.exists()

    def test_D_I4_12_adr_012_refusals_keep_their_messages(self, tmp_path: Path, capfd):
        t = _Thread(tmp_path, "pr30-c3d4e5f6")
        t.run()
        assert _main(["run", str(t.diff), "--thread", t.id, *t.dirs()]) == 1
        assert f"review: thread {t.id} already exists" in capfd.readouterr().err
        t.resume("approve")
        assert _main(["resume", t.id, "--approve", *t.dirs()]) == 1
        assert f"review: thread {t.id} is not waiting at human_gate" in capfd.readouterr().err


def _state(t: "_Thread") -> dict:
    """The checkpoint values of a thread, read without creating anything."""
    from review_graph.cli import open_saver
    from review_graph.graph import create_review_graph

    with open_saver(str(t.db)) as saver:
        snapshot = create_review_graph(checkpointer=saver).get_state(
            {"configurable": {"thread_id": t.id}}
        )
    return dict(snapshot.values)


def _decisions(t: "_Thread") -> list[dict]:
    from review_graph.cli import read_events

    return [e for e in read_events(t.jsonl)[0] if e.get("event") == "human_decision"]


def _resume_main(t: "_Thread", flag: str) -> int:
    return _main(["resume", t.id, flag, *t.dirs(), "--model", f"fake://{QUICKSTART}"])


def _fail_decision_event(monkeypatch) -> None:
    """Make only the human_decision event fail to be written (disk full)."""
    import errno

    from review_graph import cli

    original = cli.write_telemetry

    def failing(reports_path, thread_id, telemetry):
        if telemetry.get("event") == "human_decision":
            raise OSError(errno.ENOSPC, "No space left on device")
        return original(reports_path, thread_id, telemetry)

    monkeypatch.setattr(cli, "write_telemetry", failing)


class TestI4Recovery:
    """D-I4-2 a D-I4-9, D-I4-31 e D-I4-32: evidência recuperável (I4.1, ADR-013)."""

    def test_D_I4_2_md_as_directory_exits_1_and_thread_is_decided(self, tmp_path: Path, capfd):
        from review_graph.cli import thread_status

        t = _Thread(tmp_path, "pr25-a1b2c3d4")
        t.run()
        t.md.mkdir()
        capfd.readouterr()

        code = _resume_main(t, "--approve")

        err = capfd.readouterr().err
        assert code == 1, err
        assert err.startswith(f"review: cannot write evidence for thread {t.id}:"), err
        assert "repeat the same resume to record it" in err
        assert "Traceback" not in err
        assert thread_status(t.id, str(t.ckpt)) == "decided"

    def test_D_I4_32_no_temporary_md_is_left(self, tmp_path: Path, capfd):
        t = _Thread(tmp_path, "pr25-b2c3d4e5")
        t.run()
        t.md.mkdir()

        assert _resume_main(t, "--approve") == 1

        assert list(t.reports.glob(f".{t.id}.md.*.tmp")) == []
        assert sorted(p.name for p in t.reports.iterdir()) == [f"{t.id}.jsonl", f"{t.id}.md"]

    def test_D_I4_3_same_resume_recovers_the_evidence(self, tmp_path: Path, capfd):
        """D-I5-23 [guarda]: o `.md` recuperado continua igual ao `render_report`."""
        t = _Thread(tmp_path, "pr25-c3d4e5f6")
        t.run()
        t.md.mkdir()
        assert _resume_main(t, "--approve") == 1
        t.md.rmdir()
        capfd.readouterr()

        t.resume("approve", by="op", sha=SHA)

        assert f"review: evidence recovered for thread {t.id}" in capfd.readouterr().err
        from review_graph.report import render_report

        state = _state(t)
        assert state["human_decision"] == "approve"
        expected = render_report(
            state["findings"], state["diff"], state["decisions"], state["metrics"]
        )
        assert t.md.read_text() == expected == state["report"]
        assert _decisions(t) == [
            {
                "schema": 1,
                "event": "human_decision",
                "thread_id": t.id,
                "node": "human_gate",
                "decision": "approve",
                "by": "op",
                "sha": SHA,
                "ts": "2026-12-08T16:30:00Z",
            }
        ]

    def test_D_I4_4_recovery_refuses_a_different_decision(self, tmp_path: Path, capfd):
        t = _Thread(tmp_path, "pr25-d4e5f6a7")
        t.run()
        t.md.mkdir()
        assert _resume_main(t, "--approve") == 1
        jsonl = t.jsonl.read_bytes()
        capfd.readouterr()

        code = _resume_main(t, "--reject")

        err = capfd.readouterr().err
        assert code == 1
        assert (
            f"review: thread {t.id} was decided as approve; "
            "repeat with --approve to record the evidence"
        ) in err
        assert t.jsonl.read_bytes() == jsonl
        assert t.md.is_dir() and list(t.md.iterdir()) == []

    def test_D_I4_5_reject_recovery_writes_only_the_event(self, tmp_path: Path, capfd, monkeypatch):
        t = _Thread(tmp_path, "pr25-e5f6a7b8")
        t.run()
        with monkeypatch.context() as m:
            _fail_decision_event(m)
            assert _resume_main(t, "--reject") == 1
        assert _decisions(t) == []

        assert _resume_main(t, "--reject") == 0

        assert not t.md.exists()
        assert [e["decision"] for e in _decisions(t)] == ["reject"]

    def test_D_I4_6_cut_line_is_isolated_by_the_recovery(self, tmp_path: Path, capfd, monkeypatch):
        t = _Thread(tmp_path, "pr25-f6a7b8c9")
        t.run()
        with monkeypatch.context() as m:
            _fail_decision_event(m)
            assert _resume_main(t, "--reject") == 1
        with t.jsonl.open("a") as f:
            f.write('{"schema": 1, "event": "human_dec')

        assert _resume_main(t, "--reject") == 0

        last = t.jsonl.read_text().splitlines()[-1]
        assert json.loads(last)["decision"] == "reject"
        capfd.readouterr()
        assert _main(["stats", t.id, *t.dirs()]) == 0
        assert "review: ignored 1 invalid line(s)" in capfd.readouterr().err

    def test_D_I4_7_unwritable_jsonl_then_recovery(self, tmp_path: Path, capfd):
        _skip_if_root()
        t = _Thread(tmp_path, "pr25-a7b8c9d0")
        t.run()
        t.jsonl.chmod(0o400)
        capfd.readouterr()
        try:
            assert _resume_main(t, "--approve") == 1
            assert "cannot write evidence" in capfd.readouterr().err
            assert t.md.is_file()
        finally:
            t.jsonl.chmod(0o600)

        assert _resume_main(t, "--approve") == 0
        assert len(_decisions(t)) == 1

    @pytest.mark.parametrize("command", ["run", "resume"])
    def test_D_I4_8_unwritable_reports_dir(self, tmp_path: Path, capfd, command):
        from review_graph.cli import thread_status

        _skip_if_root()
        t = _Thread(tmp_path, f"pr25-{command}")
        if command == "resume":
            t.run()
        else:
            t.reports.mkdir()
        before = sorted(p.name for p in t.reports.iterdir())
        t.reports.chmod(0o500)
        capfd.readouterr()
        try:
            if command == "run":
                code = _main(
                    [
                        "run",
                        str(t.diff),
                        "--thread",
                        t.id,
                        *t.dirs(),
                        "--model",
                        f"fake://{QUICKSTART}",
                    ]
                )
            else:
                code = _resume_main(t, "--approve")
            err = capfd.readouterr().err
        finally:
            t.reports.chmod(0o700)

        assert code == 1, err
        assert f"review: cannot write to reports dir: {t.reports}" in err
        assert sorted(p.name for p in t.reports.iterdir()) == before
        if command == "run":
            assert not t.ckpt.exists()
        else:
            assert thread_status(t.id, str(t.ckpt)) == "waiting"

    def test_D_I4_9_telemetry_write_failure_after_the_graph(
        self, tmp_path: Path, capfd, monkeypatch
    ):
        import errno

        from review_graph import cli

        def failing(reports_path, thread_id, telemetry):
            raise OSError(errno.ENOSPC, "No space left on device")

        monkeypatch.setattr(cli, "write_telemetry", failing)
        t = _Thread(tmp_path, "pr25-b8c9d0e1")

        code = _main(
            ["run", str(t.diff), "--thread", t.id, *t.dirs(), "--model", f"fake://{QUICKSTART}"]
        )

        err = capfd.readouterr().err
        assert code == 1
        assert err.startswith(f"review: cannot write telemetry for thread {t.id}: "), err
        assert err.rstrip().endswith("; use a new thread"), err
        assert "Traceback" not in err

    def test_D_I4_31_interrupted_run_is_incomplete(self, tmp_path: Path, capfd):
        from review_graph.cli import open_saver, thread_status
        from review_graph.graph import ReviewState, create_review_graph
        from review_graph.state import Diff

        t = _Thread(tmp_path, "pr25-c9d0e1f2")
        t.ckpt.mkdir()
        with open_saver(str(t.db)) as saver:
            graph = create_review_graph(checkpointer=saver)
            init = ReviewState(diff=Diff(VULNERABLE_DIFF.read_text()), thread_id=t.id)
            for _event in graph.stream(init, {"configurable": {"thread_id": t.id}}):
                break

        assert thread_status(t.id, str(t.ckpt)) == "incomplete"
        assert _resume_main(t, "--approve") == 1
        assert f"thread {t.id} is not waiting at human_gate" in capfd.readouterr().err
        assert not t.reports.exists() or list(t.reports.iterdir()) == []
        assert _main(["run", str(t.diff), "--thread", t.id, *t.dirs()]) == 1
        assert f"thread {t.id} already exists" in capfd.readouterr().err

    def test_D_I4_31_decided_thread_is_decided(self, tmp_path: Path):
        from review_graph.cli import thread_status

        t = _Thread(tmp_path, "pr25-d0e1f2a3")
        t.run()
        t.resume("reject")

        assert _state(t)["human_decision"] == "reject"
        assert thread_status(t.id, str(t.ckpt)) == "decided"


def _listing(*dirs: Path) -> list[str]:
    return sorted(str(p) for d in dirs if d.exists() for p in d.rglob("*"))


class TestI4Show:
    """D-I4-28 a D-I4-30 e a parte do show do D-I4-31: `review show` (I4.10)."""

    def test_D_I4_28_show_prints_the_report_the_approve_writes(self, tmp_path: Path, capfd):
        """D-I5-23 [guarda]: o `show` continua igual ao `.md` mais `\\n`."""
        from review_graph.report import render_report

        t = _Thread(tmp_path, "pr34-a1b2c3d4")
        t.run()
        before = _listing(t.ckpt, t.reports)
        capfd.readouterr()

        code = _main(["show", t.id, "--checkpoint-dir", str(t.ckpt)])

        out = capfd.readouterr().out
        assert code == 0
        state = _state(t)
        expected = render_report(
            state["findings"], state["diff"], state["decisions"], state["metrics"]
        )
        assert out == expected + "\n"
        assert _listing(t.ckpt, t.reports) == before
        t.resume("approve")
        assert t.md.read_text() == out[:-1]

    def test_D_I4_29_show_escapes_control_characters(self, tmp_path: Path, capfd):
        from review_graph.cli import run_command

        claim = "SQL\tinjection \x1b[31mred\x9bx\x7f\x00"
        finding = {
            "file": "src/auth.py",
            "line": 14,
            "severity": "high",
            "claim": claim,
            "evidence": 'secret_key = "sk-12345-hardcoded-secret"',
        }

        def provider(node: str, prompt: str) -> str:
            return json.dumps({"findings": [finding] if node == "reviewer" else []})

        t = _Thread(tmp_path, "pr34-b2c3d4e5")
        run_command(
            diff_path=str(t.diff),
            thread_id=t.id,
            checkpoint_dir=str(t.ckpt),
            reports_dir=str(t.reports),
            model=provider,
        )
        capfd.readouterr()

        assert _main(["show", t.id, "--checkpoint-dir", str(t.ckpt)]) == 0

        out = capfd.readouterr().out
        for char in ("\x1b", "\x9b", "\x7f", "\x00"):
            assert char not in out, repr(out)
        assert "## HIGH: SQL\tinjection \\x1b[31mred\\x9bx\\x7f\\x00\n" in out, repr(out)
        assert "\n" in out

    def test_D_I4_30_show_of_unknown_or_invalid_thread(self, tmp_path: Path, capfd):
        ghost = tmp_path / "ghost"
        assert _main(["show", "nada", "--checkpoint-dir", str(ghost)]) == 1
        assert "review: unknown thread: nada" in capfd.readouterr().err
        assert not ghost.exists()

        t = _Thread(tmp_path, "pr34-c3d4e5f6")
        t.run()
        db = t.db.read_bytes()
        capfd.readouterr()
        assert _main(["show", "outra", "--checkpoint-dir", str(t.ckpt)]) == 1
        assert "review: unknown thread: outra" in capfd.readouterr().err
        assert t.db.read_bytes() == db

        assert _main(["show", "../x", "--checkpoint-dir", str(t.ckpt)]) == 1
        assert "review: invalid thread_id" in capfd.readouterr().err

    def test_D_I4_31_show_of_an_incomplete_thread(self, tmp_path: Path, capfd):
        from review_graph.cli import open_saver
        from review_graph.graph import ReviewState, create_review_graph
        from review_graph.state import Diff

        t = _Thread(tmp_path, "pr34-d4e5f6a7")
        t.ckpt.mkdir()
        with open_saver(str(t.db)) as saver:
            graph = create_review_graph(checkpointer=saver)
            init = ReviewState(diff=Diff(VULNERABLE_DIFF.read_text()), thread_id=t.id)
            for _event in graph.stream(init, {"configurable": {"thread_id": t.id}}):
                break
        capfd.readouterr()

        assert _main(["show", t.id, "--checkpoint-dir", str(t.ckpt)]) == 0
        assert capfd.readouterr().out.startswith("# Code Review Report\n")


# ---------------------------------------------------------------- épico I5


def _run_main(t: "_Thread", *extra: str) -> int:
    return _main(["run", str(t.diff), "--thread", t.id, *t.dirs(), *extra])


def _set_umask(monkeypatch_or_request, value: int) -> None:
    """Set the process umask and restore it at the end of the test."""
    import os

    old = os.umask(value)
    monkeypatch_or_request.addfinalizer(lambda: os.umask(old))


def _mode(path: Path) -> int:
    return path.stat().st_mode & 0o777


class TestI5MdMode:
    """D-I5-1 a D-I5-4: o `.md` segue o umask (I5.1, ADR-017)."""

    @pytest.mark.parametrize(("umask", "mode"), [(0o022, 0o644), (0o007, 0o660), (0o077, 0o600)])
    def test_D_I5_1_and_2_md_mode_follows_umask(self, tmp_path: Path, request, umask, mode):
        """D-I5-1 (022) e D-I5-2 (007 [novo], 077 [guarda])."""
        _set_umask(request, umask)
        t = _Thread(tmp_path, "pr40-a1b2c3d4")
        assert _run_main(t, "--model", f"fake://{QUICKSTART}") == 0
        assert _resume_main(t, "--approve") == 0

        assert _mode(t.md) == mode, oct(_mode(t.md))
        assert _mode(t.md) == _mode(t.jsonl)

    def test_D_I5_3_recovery_rewrites_md_with_umask_mode(
        self, tmp_path: Path, request, monkeypatch, capfd
    ):
        _set_umask(request, 0o022)
        t = _Thread(tmp_path, "pr40-b2c3d4e5")
        t.run()
        with monkeypatch.context() as m:
            _fail_decision_event(m)
            assert _resume_main(t, "--approve") == 1
        assert t.md.is_file() and _decisions(t) == []
        t.md.chmod(0o600)
        capfd.readouterr()

        assert _resume_main(t, "--approve") == 0

        assert f"review: evidence recovered for thread {t.id}" in capfd.readouterr().err
        assert _mode(t.md) == 0o644, oct(_mode(t.md))

    def test_D_I5_4_md_as_directory_leaves_no_temporary(self, tmp_path: Path, capfd):
        t = _Thread(tmp_path, "pr40-c3d4e5f6")
        t.run()
        t.md.mkdir()
        capfd.readouterr()

        assert _resume_main(t, "--approve") == 1

        assert "cannot write evidence" in capfd.readouterr().err
        assert list(t.reports.glob(f".{t.id}.md.*.tmp")) == []


BIDI = ROOT / "tests" / "acceptance_data" / "fake_model_bidi.json"


class TestI5ShowEscape:
    """D-I5-15 a D-I5-18: o `show` escapa bidi e invisíveis (I5.4, ADR-019)."""

    @pytest.mark.parametrize(
        ("char", "escaped"),
        [
            ("\u00ad", "\\xad"),
            ("\u061c", "\\u061c"),
            ("\u200b", "\\u200b"),
            ("\u200f", "\\u200f"),
            ("\u2028", "\\u2028"),
            ("\u202e", "\\u202e"),
            ("\u2060", "\\u2060"),
            ("\u2064", "\\u2064"),
            ("\u2066", "\\u2066"),
            ("\u2069", "\\u2069"),
            ("\ufeff", "\\ufeff"),
        ],
    )
    def test_D_I5_15_bidi_and_invisibles_are_escaped(self, char: str, escaped: str):
        from review_graph.cli import escape_control_chars

        assert escape_control_chars(char) == escaped

    def test_D_I5_16_control_chars_as_today(self):
        from review_graph.cli import escape_control_chars

        assert escape_control_chars("\x1b") == "\\x1b"
        assert escape_control_chars("\x9f") == "\\x9f"
        assert escape_control_chars("a\nb\tc") == "a\nb\tc"

    @pytest.mark.parametrize(
        "char",
        [
            "\u200a",
            "\u2027",
            "\u202f",
            "\u205f",
            "\u2070",
            "\ufefe",
            "\u00ac",
            "\u00ae",
            "é",
            "中",
            "\U0001f600",
        ],
    )
    def test_D_I5_17_neighbours_pass_unchanged(self, char: str):
        from review_graph.cli import escape_control_chars

        assert escape_control_chars(char) == char

    def test_D_I5_18_show_escapes_the_md_stays_raw(self, tmp_path: Path, capfd):
        t = _Thread(tmp_path, "pr43-a1b2c3d4")
        assert _run_main(t, "--model", f"fake://{BIDI}") == 0
        capfd.readouterr()

        assert _main(["show", t.id, "--checkpoint-dir", str(t.ckpt)]) == 0
        out = capfd.readouterr().out
        assert "\\u202e" in out
        assert "\u202e" not in out

        assert _main(["resume", t.id, "--approve", *t.dirs()]) == 0
        assert "\u202e" in t.md.read_text(encoding="utf-8")


def _chmod_back(request, *paths: Path) -> None:
    """Give write back to the paths at the end of the test, so tmp_path can be cleaned."""

    def restore() -> None:
        for p in paths:
            if p.exists():
                p.chmod(0o755 if p.is_dir() else 0o644)

    request.addfinalizer(restore)


def _tree(base: Path) -> set[str]:
    return {str(p.relative_to(base)) for p in base.rglob("*")}


def _decided_without_evidence(t: "_Thread", monkeypatch) -> None:
    """A thread decided as approve in the checkpoint with no human_decision event."""
    t.run()
    with monkeypatch.context() as m:
        _fail_decision_event(m)
        assert _resume_main(t, "--approve") == 1
    assert _decisions(t) == []


class TestI5Checkpoint:
    """D-I5-5 a D-I5-14 e D-I5-32: falhas do checkpoint (I5.3, ADR-018)."""

    @pytest.mark.parametrize("command", ["show", "run", "resume"])
    def test_D_I5_5_not_a_database_exits_1_without_traceback(
        self, tmp_path: Path, capfd, command: str
    ):
        t = _Thread(tmp_path, "pr42-a1b2c3d4")
        t.ckpt.mkdir()
        t.db.write_bytes(b"not a sqlite database " * 7 + b"x" * 6)
        assert t.db.stat().st_size == 160
        argv = {
            "show": ["show", t.id, "--checkpoint-dir", str(t.ckpt)],
            "run": ["run", str(t.diff), "--thread", t.id, *t.dirs()],
            "resume": ["resume", t.id, "--approve", *t.dirs()],
        }[command]
        capfd.readouterr()

        code = _main(argv)

        err = capfd.readouterr().err
        assert code == 1, err
        assert err.startswith(f"review: cannot use checkpoint {t.db}: "), err
        assert "Traceback" not in err
        assert not t.reports.exists() or list(t.reports.iterdir()) == []

    def test_D_I5_6_and_7_readonly_database_is_repeatable(self, tmp_path: Path, capfd, request):
        """D-I5-6: o banco 444 recusa sem traceback; D-I5-7: de volta a 644, a mesma
        chamada decide, com um human_decision só."""
        from review_graph.cli import thread_status

        _skip_if_root()
        t = _Thread(tmp_path, "pr42-b2c3d4e5")
        t.run()
        t.db.chmod(0o444)
        wal_shm = [t.ckpt / "checkpoints.db-wal", t.ckpt / "checkpoints.db-shm"]
        _chmod_back(request, t.db, *wal_shm)
        capfd.readouterr()

        code = _resume_main(t, "--approve")

        err = capfd.readouterr().err
        assert code == 1, err
        assert err.startswith(f"review: cannot use checkpoint {t.db}: "), err
        assert "Traceback" not in err
        assert not t.md.exists() and _decisions(t) == []
        assert thread_status(t.id, str(t.ckpt)) == "waiting"

        for p in (t.db, *wal_shm):
            if p.exists():
                p.chmod(0o644)

        assert _resume_main(t, "--approve") == 0
        assert t.md.is_file()
        assert len(_decisions(t)) == 1

    def test_D_I5_8_checkpoint_dir_is_a_file(self, tmp_path: Path, capfd):
        t = _Thread(tmp_path, "pr42-c3d4e5f6")
        t.ckpt.write_text("not a dir")
        before = _tree(tmp_path)
        capfd.readouterr()

        code = _run_main(t)

        err = capfd.readouterr().err
        assert code == 1, err
        assert err == f"review: cannot write to checkpoint dir: {t.ckpt}\n"
        assert not t.reports.exists()
        assert _tree(tmp_path) == before

    def test_D_I5_9_missing_levels_under_readonly_parent(self, tmp_path: Path, capfd, request):
        _skip_if_root()
        ro = tmp_path / "ro"
        ro.mkdir()
        ro.chmod(0o555)
        _chmod_back(request, ro)
        ckpt = ro / "a" / "b"
        reports = tmp_path / "new" / "x" / "y"
        before = _tree(tmp_path)
        capfd.readouterr()

        code = _main(
            [
                "run",
                str(VULNERABLE_DIFF),
                "--thread",
                "pr42-d4e5f6a7",
                "--checkpoint-dir",
                str(ckpt),
                "--reports-dir",
                str(reports),
            ]
        )

        err = capfd.readouterr().err
        assert code == 1, err
        assert err == f"review: cannot write to checkpoint dir: {ckpt}\n"
        assert not (tmp_path / "new").exists()
        assert _tree(tmp_path) == before

    def test_D_I5_10_empty_readonly_checkpoint_dir(self, tmp_path: Path, capfd, request):
        _skip_if_root()
        t = _Thread(tmp_path, "pr42-e5f6a7b8")
        t.ckpt.mkdir()
        t.ckpt.chmod(0o555)
        _chmod_back(request, t.ckpt)
        before = _tree(tmp_path)
        capfd.readouterr()

        code = _run_main(t)

        err = capfd.readouterr().err
        assert code == 1, err
        assert err == f"review: cannot write to checkpoint dir: {t.ckpt}\n"
        assert "Traceback" not in err
        assert not t.reports.exists()
        assert _tree(tmp_path) == before

    def test_D_I5_11_reports_dir_under_readonly_parent(self, tmp_path: Path, capfd, request):
        _skip_if_root()
        parent = tmp_path / "ro"
        parent.mkdir()
        parent.chmod(0o555)
        _chmod_back(request, parent)
        reports = parent / "reports"
        ckpt = tmp_path / "checkpoints"
        before = _tree(tmp_path)
        capfd.readouterr()

        code = _main(
            [
                "run",
                str(VULNERABLE_DIFF),
                "--thread",
                "pr42-f6a7b8c9",
                "--checkpoint-dir",
                str(ckpt),
                "--reports-dir",
                str(reports),
            ]
        )

        err = capfd.readouterr().err
        assert code == 1, err
        assert err == f"review: cannot write to reports dir: {reports}\n"
        assert _tree(tmp_path) == before

    def test_D_I5_12_recovery_with_readonly_database(
        self, tmp_path: Path, capfd, request, monkeypatch
    ):
        _skip_if_root()
        t = _Thread(tmp_path, "pr42-a7b8c9d0")
        _decided_without_evidence(t, monkeypatch)
        t.db.chmod(0o444)
        _chmod_back(request, t.db)
        capfd.readouterr()

        code = _resume_main(t, "--approve")

        err = capfd.readouterr().err
        assert code == 0, err
        assert f"review: evidence recovered for thread {t.id}" in err
        assert len(_decisions(t)) == 1

    def test_D_I5_32_recovery_with_readonly_checkpoint_dir(
        self, tmp_path: Path, capfd, request, monkeypatch
    ):
        _skip_if_root()
        t = _Thread(tmp_path, "pr42-b8c9d0e1")
        _decided_without_evidence(t, monkeypatch)
        reports_before = _tree(t.reports)
        jsonl = t.jsonl.read_bytes()
        md = t.md.read_bytes()
        t.ckpt.chmod(0o555)
        _chmod_back(request, t.ckpt)
        capfd.readouterr()

        code = _resume_main(t, "--approve")

        err = capfd.readouterr().err
        assert code == 1, err
        assert err.startswith(f"review: cannot use checkpoint {t.db}: "), err
        assert "Traceback" not in err
        assert _tree(t.reports) == reports_before
        assert t.jsonl.read_bytes() == jsonl and t.md.read_bytes() == md

    def test_D_I5_13_open_saver_converts_only_sqlite_errors(self, tmp_path: Path):
        import sqlite3

        from review_graph.cli import open_saver

        db = tmp_path / "checkpoints.db"
        conns = []

        with pytest.raises(ValueError) as exc:
            with open_saver(str(db)) as saver:
                conns.append(saver.conn)
                raise ValueError("x")
        assert str(exc.value) == "x"

        with pytest.raises(ValueError) as exc:
            with open_saver(str(db)) as saver:
                conns.append(saver.conn)
                raise sqlite3.OperationalError("boom")
        assert str(exc.value) == f"cannot use checkpoint {db}: boom"
        assert exc.value.__cause__ is None and exc.value.__suppress_context__

        for conn in conns:
            with pytest.raises(sqlite3.ProgrammingError):
                conn.execute("select 1")

    def test_D_I5_14_dir_usable(self, tmp_path: Path, request):
        """Função escolhida: `dir_usable(path: Path) -> bool`, em `cli.py`."""
        from review_graph.cli import dir_usable

        _skip_if_root()
        ok = tmp_path / "ok"
        ok.mkdir()
        ro = tmp_path / "ro"
        ro.mkdir()
        ro.chmod(0o555)
        _chmod_back(request, ro)
        a_file = tmp_path / "file"
        a_file.write_text("x")
        before = _tree(tmp_path)

        assert dir_usable(ok) is True
        assert dir_usable(ro) is False
        assert dir_usable(ok / "new" / "deeper") is True
        assert dir_usable(ro / "new") is False
        assert dir_usable(a_file) is False
        assert dir_usable(a_file / "child") is False
        assert _tree(tmp_path) == before


def _rewrite_jsonl(t: "_Thread", edit) -> None:
    """Rewrite the node lines of the thread's .jsonl through ``edit(line, event) -> line``."""
    lines = t.jsonl.read_text().splitlines()
    out = [edit(line, json.loads(line)) for line in lines]
    t.jsonl.write_text("".join(f"{line}\n" for line in out if line is not None))


class TestI5IncompleteTelemetry:
    """D-I5-24 a D-I5-31: o resume recusa a thread com telemetria incompleta (I5.6, ADR-021)."""

    def _assert_refused(self, t: "_Thread", capfd) -> None:
        from review_graph.cli import thread_status

        jsonl = t.jsonl.read_bytes() if t.jsonl.exists() else None
        capfd.readouterr()

        code = _resume_main(t, "--approve")

        err = capfd.readouterr().err
        assert code == 1, err
        hint = "" if jsonl is not None else "; or repeat with the --reports-dir of the run"
        assert err == (
            f"review: thread {t.id} has incomplete telemetry; use a new thread "
            f"(reports dir: {t.reports}){hint}\n"
        )
        assert not t.md.exists()
        assert (t.jsonl.read_bytes() if t.jsonl.exists() else None) == jsonl
        assert thread_status(t.id, str(t.ckpt)) == "waiting"

    def test_D_I5_24_missing_node_line_is_refused(self, tmp_path: Path, capfd):
        t = _Thread(tmp_path, "pr45-a1b2c3d4")
        t.run()
        _rewrite_jsonl(t, lambda line, e: None if e.get("node") == "security" else line)
        self._assert_refused(t, capfd)

    def test_D_I5_25_missing_jsonl_is_refused(self, tmp_path: Path, capfd):
        t = _Thread(tmp_path, "pr45-b2c3d4e5")
        t.run()
        t.jsonl.unlink()
        self._assert_refused(t, capfd)

    def test_D_I5_26_cut_node_line_counts_as_missing(self, tmp_path: Path, capfd):
        t = _Thread(tmp_path, "pr45-c3d4e5f6")
        t.run()
        _rewrite_jsonl(
            t, lambda line, e: line[: len(line) // 2] if e.get("node") == "security" else line
        )
        self._assert_refused(t, capfd)

    def test_D_I5_27_run_without_model_still_resumes(self, tmp_path: Path, capfd):
        t = _Thread(tmp_path, "pr45-d4e5f6a7")
        assert _run_main(t) == 0
        assert not t.jsonl.exists()

        assert _main(["resume", t.id, "--approve", *t.dirs()]) == 0

        assert [e["event"] for e in t.events()] == ["human_decision"]

    def test_D_I5_28_trailing_invalid_line_is_ignored(self, tmp_path: Path, capfd):
        t = _Thread(tmp_path, "pr45-e5f6a7b8")
        t.run()
        with t.jsonl.open("a") as f:
            f.write('{"cut": \n')

        assert _resume_main(t, "--approve") == 0

    def test_D_I5_29_node_lines_without_event_key(self, tmp_path: Path, capfd):
        t = _Thread(tmp_path, "pr45-f6a7b8c9")
        t.run()
        _rewrite_jsonl(t, lambda line, e: json.dumps({k: v for k, v in e.items() if k != "event"}))
        assert all("event" not in e for e in t.events())

        assert _resume_main(t, "--approve") == 0

    def test_D_I5_30_decided_thread_recovers_without_node_lines(
        self, tmp_path: Path, capfd, monkeypatch
    ):
        t = _Thread(tmp_path, "pr45-a7b8c9d0")
        _decided_without_evidence(t, monkeypatch)
        t.jsonl.unlink()
        capfd.readouterr()

        assert _resume_main(t, "--approve") == 0

        assert f"review: evidence recovered for thread {t.id}" in capfd.readouterr().err
        assert len(_decisions(t)) == 1

    def test_D_I5_31_show_does_not_check_telemetry(self, tmp_path: Path, capfd):
        t = _Thread(tmp_path, "pr45-b8c9d0e1")
        t.run()
        _rewrite_jsonl(t, lambda line, e: None if e.get("node") == "security" else line)
        capfd.readouterr()

        assert _main(["show", t.id, "--checkpoint-dir", str(t.ckpt)]) == 0

    def test_unhashable_node_value_is_ignored(self, tmp_path: Path, capfd):
        """Além da especificação (I5.6): uma linha válida com `node` não hashável não
        derruba o resume com traceback; ela só não conta como linha de nó."""
        t = _Thread(tmp_path, "pr45-c9d0e1f2")
        t.run()
        with t.jsonl.open("a") as f:
            f.write('{"node": []}\n{"event": "node", "node": {"a": 1}}\n')
        capfd.readouterr()

        assert _resume_main(t, "--approve") == 0


class TestI6DirUsable:
    """D-I6-1: um symlink pendente não é uma pasta usável."""

    def test_D_I6_1_dangling_symlink_is_not_usable(self, tmp_path: Path):
        from review_graph.cli import dir_usable

        link = tmp_path / "dangling"
        link.symlink_to(tmp_path / "missing-target")
        real = tmp_path / "real"
        real.mkdir()
        before = _tree(tmp_path)

        assert dir_usable(link) is False
        assert dir_usable(link / "child") is False
        assert dir_usable(real) is True
        assert _tree(tmp_path) == before


class TestI6ReportsDirInRefusal:
    """D-I6-2, D-I6-3, D-I6-5 e D-I6-6: a recusa cita o --reports-dir (I6.1b, ADR-023) e
    vale também com --reject (I6.2)."""

    @pytest.mark.parametrize("flag", ["--approve", "--reject"], ids=["D_I6_2", "D_I6_3"])
    def test_D_I6_2_and_3_missing_reports_dir_is_named(self, tmp_path: Path, capfd, flag):
        t = _Thread(tmp_path, "pr55-a1b2c3d4")
        t.run()
        other = tmp_path / "other-reports"
        capfd.readouterr()

        code = _main(
            ["resume", t.id, flag, "--checkpoint-dir", str(t.ckpt), "--reports-dir", str(other)]
        )

        err = capfd.readouterr().err
        assert code == 1, err
        assert f"(reports dir: {other})" in err
        assert not other.exists()

    def test_D_I6_5_reject_with_incomplete_telemetry_is_refused(self, tmp_path: Path, capfd):
        from review_graph.cli import thread_status

        t = _Thread(tmp_path, "pr56-b2c3d4e5")
        t.run()
        _rewrite_jsonl(t, lambda line, e: None if e.get("node") == "security" else line)
        jsonl = t.jsonl.read_bytes()
        capfd.readouterr()

        code = _resume_main(t, "--reject")

        err = capfd.readouterr().err
        assert code == 1, err
        assert (
            f"review: thread {t.id} has incomplete telemetry; use a new thread "
            f"(reports dir: {t.reports})" in err
        )
        assert thread_status(t.id, str(t.ckpt)) == "waiting"
        assert t.jsonl.read_bytes() == jsonl
        assert not t.md.exists()

    def test_D_I6_6_reject_with_complete_telemetry_is_recorded(self, tmp_path: Path):
        t = _Thread(tmp_path, "pr56-c3d4e5f6")
        t.run()

        assert _resume_main(t, "--reject") == 0

        assert [e["decision"] for e in _decisions(t)] == ["reject"]


INVISIBLE = ROOT / "tests" / "acceptance_data" / "fake_model_invisible.json"


class TestI6ShowEscape:
    """D-I6-7 a D-I6-10: classe de escape ampliada (I6.3, ADR-024)."""

    @pytest.mark.parametrize(
        ("char", "escaped"),
        [
            ("\U000e0000", "\\U000e0000"),
            ("\U000e0001", "\\U000e0001"),
            ("\U000e007f", "\\U000e007f"),
            ("\ufff9", "\\ufff9"),
            ("\ufffa", "\\ufffa"),
            ("\ufffb", "\\ufffb"),
            ("\u180e", "\\u180e"),
            ("\u034f", "\\u034f"),
            ("\u115f", "\\u115f"),
            ("\u1160", "\\u1160"),
            ("\u3164", "\\u3164"),
            ("\uffa0", "\\uffa0"),
        ],
    )
    def test_D_I6_7_new_invisibles_are_escaped(self, char: str, escaped: str):
        from review_graph.cli import escape_control_chars

        assert escape_control_chars(char) == escaped

    def test_D_I6_8_rlo_newline_and_tab_as_today(self):
        from review_graph.cli import escape_control_chars

        assert escape_control_chars("\u202e") == "\\u202e"
        assert escape_control_chars("a\nb\tc") == "a\nb\tc"

    @pytest.mark.parametrize(
        "char",
        ["\ufffc", "\u180a", "\u034e", "\u115e", "\u3163", "\uff9f", "\U000dffff", "\U000e1000"],
    )
    def test_D_I6_9_neighbours_pass_unchanged(self, char: str):
        from review_graph.cli import escape_control_chars

        assert escape_control_chars(char) == char

    def test_D_I6_10_show_escapes_tag_block_md_stays_raw(self, tmp_path: Path, capfd):
        t = _Thread(tmp_path, "pr52-a1b2c3d4")
        assert _run_main(t, "--model", f"fake://{INVISIBLE}") == 0
        capfd.readouterr()

        assert _main(["show", t.id, "--checkpoint-dir", str(t.ckpt)]) == 0
        out = capfd.readouterr().out
        assert "\\U000e0001" in out
        assert "\U000e0001" not in out

        assert _main(["resume", t.id, "--approve", *t.dirs()]) == 0
        assert "\U000e0001" in t.md.read_text(encoding="utf-8")


def test_D_I7_1_5_node_event_carries_reason_and_served_model() -> None:
    from review_graph.cli import node_event

    result = {
        "decisions": {"reviewer": "inconclusive"},
        "metrics": {"reviewer": {"reason": "http_error", "served_model": "m-1"}},
    }
    event = node_event("t", "reviewer", None, result)
    assert (event["reason"], event["served_model"], event["schema"]) == ("http_error", "m-1", 1)
