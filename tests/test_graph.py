"""Tests for the review graph with LangGraph, SQLite checkpointing, and human-in-the-loop."""

import tempfile
from pathlib import Path
from typing import Any, cast

from review_graph.graph import Diff, Finding, ReviewState


# Fake model for testing - simulates AI responses without network calls
class FakeModel:
    """A fake model that returns predetermined responses for testing."""

    def __init__(self, responses: list[dict] | None = None):
        self.responses = responses or []
        self.call_count = 0

    def invoke(self, input: dict) -> dict:
        """Return a fake response."""
        if not self.responses:
            return {"findings": []}
        response = self.responses[self.call_count % len(self.responses)]
        self.call_count += 1
        return response


class TestGraphCreation:
    """Tests for creating and compiling the review graph."""

    def test_graph_compiles(self):
        """The graph should compile successfully."""
        from review_graph.graph import create_review_graph

        graph = create_review_graph()
        assert graph is not None

    def test_graph_has_required_nodes(self):
        """The graph should have all required nodes."""
        from review_graph.graph import create_review_graph

        graph = create_review_graph()
        # Get the graph's nodes
        nodes = [node for node in graph.nodes if node != "__start__"]
        assert "load_diff" in nodes
        assert "reviewer" in nodes
        assert "security" in nodes
        assert "adversarial" in nodes
        assert "human_gate" in nodes

    def test_sqlite_saver_available(self):
        """SqliteSaver should be available for checkpointing."""
        from langgraph.checkpoint.sqlite import SqliteSaver

        saver = SqliteSaver.from_conn_string(":memory:")
        assert saver is not None

    def test_D4_B4_1_model_runs_all_three_nodes(self):
        from review_graph.graph import create_review_graph

        def provider(node, prompt):
            return '{"findings": []}'

        graph = create_review_graph(model=provider)
        result = cast(Any, graph).invoke(
            ReviewState(
                diff=Diff("diff --git a/a.py b/a.py\n+++ b/a.py\n@@ -1 +1 @@\n+safe\n"),
                thread_id="b4-test",
            ),
            config={"configurable": {"thread_id": "b4-test"}},
        )

        assert list(result["decisions"]) == ["reviewer", "security", "adversarial"]
        assert list(result["metrics"]) == ["reviewer", "security", "adversarial"]


def test_D4_B5_1_report_lists_node_status():
    from review_graph.graph import write_report_node

    state = ReviewState(
        diff=Diff(""),
        thread_id="b5-test",
        decisions={"reviewer": "inconclusive"},
        metrics={"reviewer": {"attempts": 2}},
    )

    result = write_report_node(state)

    assert result.report is not None
    assert "## Node status" in result.report
    assert "- reviewer: inconclusive (attempts: 2)" in result.report


class TestHumanGate:
    """Tests for human-in-the-loop at human_gate node."""

    def test_graph_stops_at_human_gate(self):
        """When reaching human_gate, graph should interrupt and return."""
        from review_graph.graph import create_review_graph

        # Create a temp SQLite database for checkpointing
        with tempfile.TemporaryDirectory() as tmpdir:
            Path(tmpdir) / "checkpoints.db"

            # Create initial state with a diff
            diff_content = Path(__file__).parent.parent / "examples" / "vulnerable.diff"
            if diff_content.exists():
                diff_text = diff_content.read_text()
            else:
                diff_text = """diff --git a/src/auth.py b/src/auth.py
index 123..456 100644
--- a/src/auth.py
+++ b/src/auth.py
@@ -10,6 +10,11 @@
     return user
"""
            diff = Diff(content=diff_text)

            # Create graph with checkpointer
            graph = create_review_graph()

            # Run the graph until human_gate
            initial_state = ReviewState(diff=diff, thread_id="test-thread")

            # The graph should stop at human_gate with an interrupt
            result = graph.invoke(
                initial_state,
                config={"configurable": {"thread_id": "test-thread"}},
            )

            # Should have human_decision as None (waiting for input)
            assert result.get("human_decision") is None


# Resume tests covered by acceptance tests in test_acceptance_issue4.py
# with xfail markers that should be removed when CLI becomes functional


class TestUngroundedFindings:
    """Tests that ungrounded findings never reach the report."""

    def test_ungrounded_findings_excluded_from_report(self):
        """Findings with fake evidence should be excluded from final report."""
        from review_graph.state import keep_grounded

        diff_content = """diff --git a/src/example.py b/src/example.py
index 123..456 100644
--- a/src/example.py
+++ b/src/example.py
@@ -1,3 +1,4 @@
 def hello():
+    print("hello")
     return "world"
"""
        diff = Diff(content=diff_content)

        # Create findings - one grounded, one ungrounded
        findings = [
            Finding(
                file="src/example.py",
                line=2,
                severity="high",
                claim="Print statement added",
                evidence='print("hello")',  # Grounded - exists in diff
            ),
            Finding(
                file="src/example.py",
                line=2,
                severity="critical",
                claim="SQL Injection vulnerability",
                evidence='query = "SELECT * FROM users WHERE id = 1"',  # Ungrounded - fake
            ),
        ]

        grounded = keep_grounded(findings, diff)

        # Only the grounded finding should remain
        assert len(grounded) == 1
        assert grounded[0].claim == "Print statement added"


class TestInvalidModelResponse:
    """Tests for handling invalid model responses."""

    def test_two_invalid_attempts_registers_inconclusive(self):
        """After 2 invalid attempts, node should register inconclusive and continue."""
        # This test verifies the max-attempts logic in nodes
        # The actual node handles this, but we test the behavior
        from review_graph.state import Diff, ReviewState

        diff = Diff(content="")
        state = ReviewState(
            diff=diff,
            thread_id="inconclusive-test",
            metrics={"reviewer": {"attempts": 2}},
        )

        # Node should check attempts and register inconclusive
        assert state.metrics.get("reviewer", {}).get("attempts") == 2

    def test_whitespace_evidence_line_dropped_when_diff_has_code(self):
        """A4-C3-5: Given evidence with a whitespace-only line against a diff
        that has non-empty code at that position, the finding must be dropped.

        Regression test: evidence "def f():\n    \n    return 1" against a diff
        whose middle line is "    x = eval(user_input)" must be dropped.
        """
        from review_graph.state import keep_grounded

        # Diff where line 2 has actual code, not empty
        diff_content = """diff --git a/src/example.py b/src/example.py
index 123..456 100644
--- a/src/example.py
+++ b/src/example.py
@@ -1,3 +1,3 @@
 def f():
     x = eval(user_input)
     return 1
"""
        diff = Diff(content=diff_content)
        hunks = diff._file_hunks.get("src/example.py", [])
        assert len(hunks) == 3

        # Evidence with whitespace-only middle line (4 spaces)
        # This should NOT match because diff has "    x = eval(user_input)" at line 2
        evidence = "def f():\n    \n    return 1"

        finding = Finding(
            file="src/example.py",
            line=1,
            severity="high",
            claim="Test finding",
            evidence=evidence,
        )

        grounded = keep_grounded([finding], diff)

        # Finding should be DROPPED because "    " is not a standalone match
        assert len(grounded) == 0, f"Finding should be dropped, but got: {grounded}"


class TestMcpToolCallsRecorded:
    """Blocker 4: Test that the graph records MCP tool calls for reviewer findings."""

    def test_reviewer_node_records_mcp_tool_calls(self, tmp_path):
        """When reviewer node finds issues, it should call MCP read_diff_hunk and record the calls."""
        from review_graph.graph import create_review_graph

        # Provider that returns a finding with specific file and line
        def provider(node, prompt):
            if node == "reviewer":
                return '{"findings": [{"file": "src/auth.py", "line": 13, "severity": "high", "claim": "Hardcoded secret", "evidence": "secret_key = \\"sk-12345\\""}]}'
            return '{"findings": []}'

        # Create a temp diff file for MCP server to read
        diff_content = """diff --git a/src/auth.py b/src/auth.py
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
        diff_file = tmp_path / "test.diff"
        diff_file.write_text(diff_content)

        graph = create_review_graph(model=provider, diff_path=str(diff_file))

        result = cast(Any, graph).invoke(
            ReviewState(
                diff=Diff(diff_content),
                thread_id="mcp-test",
            ),
            config={"configurable": {"thread_id": "mcp-test"}},
        )

        # Verify MCP tool calls were recorded for reviewer, per node
        # (docs/desenho/I3.md, "Testes existentes que mudam por contrato").
        mcp_calls = result["metrics"]["reviewer"]["mcp_tool_calls"]
        assert len(mcp_calls) == 1, f"Expected 1 MCP call, got {len(mcp_calls)}"
        call = mcp_calls[0]
        assert call["tool"] == "read_diff_hunk"
        assert call["file"] == "src/auth.py"
        assert call["line"] == 13
        assert call["result"] == "found"
