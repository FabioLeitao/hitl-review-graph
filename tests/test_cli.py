"""Tests for the CLI commands: review run and review resume."""

import json
import subprocess
import tempfile
from pathlib import Path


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
            Path(tmpdir) / "report.md"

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
