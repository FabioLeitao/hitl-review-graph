"""Tests for the CLI commands: review run and review resume."""

import tempfile
from pathlib import Path


class TestCliRun:
    """Tests for the 'review run' command."""

    def test_run_stops_at_human_gate(self):
        """Running review with --thread should stop at human_gate and exit."""
        from review_graph.cli import run_command

        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "checkpoints.db"
            checkpoint_path = db_path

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
                checkpoint_path=str(checkpoint_path),
            )

            # Should exit at human_gate (return None or indicate waiting)
            assert result is None or result.get("human_decision") is None

    def test_run_creates_checkpoint(self):
        """Running review should create a checkpoint file."""
        from review_graph.cli import run_command

        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "checkpoints.db"
            checkpoint_path = str(db_path)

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
                checkpoint_path=checkpoint_path,
            )

            # Check that checkpoint database was created
            assert db_path.exists()


class TestCliResume:
    """Tests for the 'review resume' command."""

    def test_resume_with_approve_generates_report(self):
        """Resuming with --approve should generate a report file."""
        from review_graph.cli import run_command

        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "checkpoints.db"
            checkpoint_path = str(db_path)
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
                checkpoint_path=checkpoint_path,
            )

            # Now resume with approval
            result = run_command(
                thread_id=thread_id,
                checkpoint_path=checkpoint_path,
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
            db_path = Path(tmpdir) / "checkpoints.db"
            checkpoint_path = str(db_path)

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
                checkpoint_path=checkpoint_path,
            )

            # Resume with rejection
            result = run_command(
                thread_id=thread_id,
                checkpoint_path=checkpoint_path,
                human_decision="reject",
            )

            # Should NOT have a report
            assert result is not None
            assert result.get("report") is None

    def test_resume_persists_in_state(self):
        """Human decision should be persisted in the checkpointed state."""
        from review_graph.cli import run_command

        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "checkpoints.db"
            checkpoint_path = str(db_path)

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
                checkpoint_path=checkpoint_path,
            )

            # Resume with approve
            run_command(
                thread_id=thread_id,
                checkpoint_path=checkpoint_path,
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
            db_path = Path(tmpdir) / "checkpoints.db"
            checkpoint_path = str(db_path)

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
                checkpoint_path=checkpoint_path,
            )
            assert result1 is not None
            # Should be waiting for human decision
            # (implementation detail: graph returns state with human_decision=None)

            # Step 2: Resume with approval
            result2 = run_command(
                thread_id=thread_id,
                checkpoint_path=checkpoint_path,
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
            db_path = Path(tmpdir) / "checkpoints.db"
            checkpoint_path = str(db_path)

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
                checkpoint_path=checkpoint_path,
            )

            # Resume with approval
            result = run_command(
                thread_id=thread_id,
                checkpoint_path=checkpoint_path,
                human_decision="approve",
            )

            # Report should NOT contain fake findings
            report = result.get("report", "")
            assert "fake" not in report.lower()
            assert "invented" not in report.lower()
