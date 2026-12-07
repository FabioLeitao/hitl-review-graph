"""Tests for state types and grounding filter."""

import pytest

from review_graph.state import Diff, Finding, ReviewState


class TestFinding:
    """Tests for Finding validation."""

    def test_valid_finding(self):
        finding = Finding(
            file="src/example.py",
            line=10,
            severity="high",
            claim="SQL injection vulnerability",
            evidence='query = f"SELECT * FROM users WHERE id = {user_id}"',
        )
        assert finding.file == "src/example.py"
        assert finding.line == 10
        assert finding.severity == "high"

    def test_invalid_empty_file(self):
        with pytest.raises(ValueError, match="file cannot be empty"):
            Finding(file="", line=10, severity="high", claim="test", evidence="test")

    def test_invalid_line_zero(self):
        with pytest.raises(ValueError, match="line must be >= 1"):
            Finding(file="test.py", line=0, severity="high", claim="test", evidence="test")

    def test_invalid_empty_claim(self):
        with pytest.raises(ValueError, match="claim cannot be empty"):
            Finding(file="test.py", line=10, severity="high", claim="", evidence="test")

    def test_invalid_empty_evidence(self):
        with pytest.raises(ValueError, match="evidence cannot be empty"):
            Finding(file="test.py", line=10, severity="high", claim="test", evidence="")


class TestDiff:
    """Tests for Diff parsing and evidence checking."""

    def test_parse_simple_diff(self):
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
        assert "src/example.py" in diff._file_hunks
        hunks = diff._file_hunks["src/example.py"]
        assert len(hunks) == 3  # context line + added line + context line
        assert hunks[0] == (1, "def hello():")
        assert hunks[1] == (2, '    print("hello")')
        assert hunks[2] == (3, '    return "world"')

    def test_contains_evidence_found(self):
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
        assert diff.contains("src/example.py", 'print("hello")') is True
        assert diff.contains("src/example.py", "hello") is True

    def test_contains_evidence_not_found(self):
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
        assert diff.contains("src/example.py", 'print("world")') is False
        assert diff.contains("src/example.py", "nonexistent") is False

    def test_contains_wrong_file(self):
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
        assert diff.contains("src/other.py", 'print("hello")') is False

    def test_removed_lines_not_in_new_file(self):
        """Removed lines (-) should not advance line numbers in new file."""
        diff_content = """diff --git a/src/example.py b/src/example.py
index 123..456 100644
--- a/src/example.py
+++ b/src/example.py
@@ -1,4 +1,3 @@
 def hello():
-    print("old")
     return "world"
"""
        diff = Diff(content=diff_content)
        hunks = diff._file_hunks["src/example.py"]
        # Line numbers should be 1, 2 (not 1, 3)
        assert hunks[0] == (1, "def hello():")
        assert hunks[1] == (2, '    return "world"')


class TestKeepGrounded:
    """Tests for the keep_grounded filter function."""

    def test_keep_grounded_filters_ungrounded_findings(self):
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
        findings = [
            Finding(
                file="src/example.py",
                line=2,
                severity="high",
                claim="Print statement added",
                evidence='print("hello")',  # This exists in diff
            ),
            Finding(
                file="src/example.py",
                line=2,
                severity="medium",
                claim="Print statement added",
                evidence='print("goodbye")',  # This does NOT exist in diff
            ),
        ]

        from review_graph.state import keep_grounded

        grounded = keep_grounded(findings, diff)
        assert len(grounded) == 1
        assert grounded[0].evidence == 'print("hello")'

    def test_keep_grounded_empty_list(self):
        diff = Diff(content="")
        from review_graph.state import keep_grounded

        assert keep_grounded([], diff) == []

    def test_keep_grounded_all_ungrounded(self):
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
        findings = [
            Finding(
                file="src/example.py",
                line=2,
                severity="high",
                claim="Test",
                evidence="nonexistent",
            ),
        ]

        from review_graph.state import keep_grounded

        assert keep_grounded(findings, diff) == []

    def test_keep_grounded_rejects_single_char_evidence(self):
        """Single-character evidence should be rejected as too short to be meaningful."""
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
        findings = [
            Finding(
                file="src/example.py",
                line=2,
                severity="high",
                claim="Test",
                evidence="p",  # Single character - should be rejected
            ),
        ]

        from review_graph.state import keep_grounded

        assert keep_grounded(findings, diff) == []

    def test_keep_grounded_rejects_empty_evidence(self):
        """Empty evidence should be rejected (validated at Finding creation)."""
        from review_graph.state import Finding

        # Finding creation should reject empty evidence
        with pytest.raises(ValueError, match="evidence cannot be empty"):
            Finding(
                file="src/example.py",
                line=2,
                severity="high",
                claim="Test",
                evidence="",
            )

    def test_keep_grounded_checks_line_number(self):
        """Finding.line should be validated against the diff's line numbers."""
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
        # Line 999 doesn't exist in the diff
        findings = [
            Finding(
                file="src/example.py",
                line=999,
                severity="high",
                claim="Test",
                evidence='print("hello")',  # Evidence exists but at wrong line
            ),
        ]

        from review_graph.state import keep_grounded

        # Should reject because line 999 doesn't exist in the diff
        assert keep_grounded(findings, diff) == []

    def test_keep_grounded_multiline_evidence(self):
        """Multi-line evidence should match when it spans multiple lines in the diff."""
        diff_content = """diff --git a/src/example.py b/src/example.py
index 123..456 100644
--- a/src/example.py
+++ b/src/example.py
@@ -1,3 +1,5 @@
 def hello():
+    print("hello")
+    print("world")
     return "world"
 """
        diff = Diff(content=diff_content)
        findings = [
            Finding(
                file="src/example.py",
                line=2,
                severity="high",
                claim="Two print statements added",
                evidence='print("hello")\n    print("world")',  # Multi-line evidence
            ),
        ]

        from review_graph.state import keep_grounded

        # Should accept multi-line evidence that exists in the diff
        grounded = keep_grounded(findings, diff)
        assert len(grounded) == 1
        assert grounded[0].evidence == 'print("hello")\n    print("world")'

    def test_keep_grounded_rejects_empty_line_in_multiline_evidence(self):
        """Empty line in multi-line evidence should be rejected (would match any line via substring)."""
        # Diff does NOT have a blank line, but evidence has an empty line
        # The empty line '' would match any line via substring, so this must be rejected
        diff_content = """diff --git a/src/example.py b/src/example.py
index 123..456 100644
--- a/src/example.py
+++ b/src/example.py
@@ -1,3 +1,5 @@
 def hello():
+    print("hello")
+    print("world")
     return "world"
 """
        diff = Diff(content=diff_content)
        findings = [
            Finding(
                file="src/example.py",
                line=2,
                severity="high",
                claim="Two print statements with empty line",
                evidence='print("hello")\n\n    print("world")',  # Empty line in middle - should NOT match
            ),
        ]

        from review_graph.state import keep_grounded

        # Should reject because empty line in evidence would match any line via substring
        # (the diff has no blank line at position 3 - it has 'print("world")' there)
        assert keep_grounded(findings, diff) == []

    def test_keep_grounded_exact_match_after_strip(self):
        """Evidence must match the diff line exactly after stripping whitespace.

        'x = 1' should NOT match '    x = 10' even though both strip to 'x = 1' vs 'x = 10'.
        Uses multi-line evidence to trigger the fixed comparison logic.
        """
        diff_content = """diff --git a/src/example.py b/src/example.py
index 123..456 100644
--- a/src/example.py
+++ b/src/example.py
@@ -1,3 +1,3 @@
 def f():
     x = 10
     return 1
"""
        diff = Diff(content=diff_content)
        findings = [
            Finding(
                file="src/example.py",
                line=2,
                severity="high",
                claim="Assignment mismatch",
                evidence="x = 1\nreturn 1",  # Multi-line evidence triggers exact comparison
            ),
        ]

        from review_graph.state import keep_grounded

        grounded = keep_grounded(findings, diff)
        assert len(grounded) == 0, f"Finding should be dropped, got: {grounded}"

    def test_keep_grounded_exact_match_with_whitespace(self):
        """Evidence with leading/trailing whitespace should match exact diff content after strip.

        Uses multi-line evidence to trigger the fixed comparison logic.
        """
        diff_content = """diff --git a/src/example.py b/src/example.py
index 123..456 100644
--- a/src/example.py
+++ b/src/example.py
@@ -1,3 +1,3 @@
 def f():
     x = 1
     return 1
"""
        diff = Diff(content=diff_content)
        # Evidence with extra leading/trailing spaces - after strip both become "x = 1"
        findings = [
            Finding(
                file="src/example.py",
                line=2,
                severity="high",
                claim="Assignment with extra spaces",
                evidence="    x = 1    \nreturn 1",  # Multi-line evidence triggers exact comparison after strip
            ),
        ]

        from review_graph.state import keep_grounded

        grounded = keep_grounded(findings, diff)
        assert len(grounded) == 1
        assert grounded[0].evidence == "    x = 1    \nreturn 1"


class TestReviewState:
    """Tests for ReviewState."""

    def test_initial_state(self):
        diff = Diff(content="")
        state = ReviewState(diff=diff, thread_id="test-1")
        assert state.thread_id == "test-1"
        assert state.findings == []
        assert state.decisions == {}
        assert state.metrics == {}
        assert state.human_decision is None
        assert state.report is None
