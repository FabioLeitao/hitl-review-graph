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

    def test_D4_R1_1_invert_exact_match_with_whitespace_rejected(self):
        """D4-R1-1: Evidence with extra whitespace should be REJECTED (inverted from old test).

        Given diff with '    x = 1' / '    return 1', evidence with extra spaces
        should be dropped. Whitespace is significant per G1-G6.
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
        # Evidence with extra leading/trailing spaces - should NOT match (whitespace significant)
        findings = [
            Finding(
                file="src/example.py",
                line=2,
                severity="high",
                claim="Assignment with extra spaces",
                evidence="    x = 1    \nreturn 1",  # Extra spaces - should be rejected
            ),
            Finding(
                file="src/example.py",
                line=2,
                severity="high",
                claim="Assignment with tab",
                evidence="\tx = 1\n    return 1",  # Tab instead of spaces - should be rejected
            ),
            Finding(
                file="src/example.py",
                line=2,
                severity="high",
                claim="Correct evidence",
                evidence="x = 1\n    return 1",  # Exact match (no extra indent on first line) - should be kept
            ),
            Finding(
                file="src/example.py",
                line=2,
                severity="high",
                claim="Last line missing indent",
                evidence="x = 1\nreturn 1",  # Last line missing indent - should be rejected
            ),
        ]

        from review_graph.state import keep_grounded

        grounded = keep_grounded(findings, diff)
        assert len(grounded) == 1, (
            f"Expected 1 grounded, got {len(grounded)}: {[f.evidence for f in grounded]}"
        )
        assert grounded[0].evidence == "x = 1\n    return 1"

    def test_D4_R1_2_whitespace_only_evidence_rejected(self):
        """D4-R1-2: Evidence with only whitespace (or minimal after strip) should be rejected.

        G1: len(evidence.strip()) < 2 -> rejected, any number of lines.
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
        findings = [
            Finding(
                file="src/example.py", line=2, severity="high", claim="Test", evidence="  "
            ),  # Only spaces
            Finding(
                file="src/example.py", line=2, severity="high", claim="Test", evidence=" x"
            ),  # One char after strip
            Finding(
                file="src/example.py", line=2, severity="high", claim="Test", evidence="\n \n"
            ),  # Newline + space + newline
        ]

        from review_graph.state import keep_grounded

        grounded = keep_grounded(findings, diff)
        assert len(grounded) == 0, f"All should be rejected, got: {[f.evidence for f in grounded]}"

    def test_D4_R1_3_token_boundary_x_equals_1_vs_10(self):
        """D4-R1-3: Token boundary - 'x = 1' should not match 'x = 10'.

        But 'x = 1' should match 'y = x = 10; x = 1' (second occurrence).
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
                file="src/example.py", line=2, severity="high", claim="Test", evidence="x = 1"
            ),  # Should NOT match x = 10
        ]

        from review_graph.state import keep_grounded

        grounded = keep_grounded(findings, diff)
        assert len(grounded) == 0, "x = 1 should not match x = 10 (token boundary)"

        # Second occurrence test
        diff_content2 = """diff --git a/src/example.py b/src/example.py
index 123..456 100644
--- a/src/example.py
+++ b/src/example.py
@@ -1,3 +1,3 @@
 def f():
     y = x = 10; x = 1
     return 1
"""
        diff2 = Diff(content=diff_content2)
        findings2 = [
            Finding(
                file="src/example.py", line=2, severity="high", claim="Test", evidence="x = 1"
            ),  # Should match second occurrence
        ]
        grounded2 = keep_grounded(findings2, diff2)
        assert len(grounded2) == 1, "x = 1 should match second occurrence in 'y = x = 10; x = 1'"

    def test_D4_R1_4_token_boundary_residue_x_equals_1_5(self):
        """D4-R1-4: Residue - 'x = 1' IS kept against 'x = 1.5' (documented limitation).

        G5: '.' is not a word char, so 'x = 1' matches 'x = 1.5' at token boundary.
        This is accepted as documented residue.
        """
        diff_content = """diff --git a/src/example.py b/src/example.py
index 123..456 100644
--- a/src/example.py
+++ b/src/example.py
@@ -1,3 +1,3 @@
 def f():
     x = 1.5
     return 1
"""
        diff = Diff(content=diff_content)
        findings = [
            Finding(
                file="src/example.py", line=2, severity="high", claim="Test", evidence="x = 1"
            ),  # Should match (residue)
        ]

        from review_graph.state import keep_grounded

        grounded = keep_grounded(findings, diff)
        assert len(grounded) == 1, "x = 1 matches x = 1.5 (residue: '.' not word char)"

    def test_D4_R1_5_trailing_newline_and_form_feed(self):
        """D4-R1-5: Trailing '\n' in evidence is treated as single line (G2); form feed in diff line preserved.

        Evidence 'foo\n' -> single line 'foo' (G2 removes trailing \n), matches as substring with token boundary.
        Diff line with '\x0c' in middle -> evidence citing full line is kept.
        Both 'foo' (substring) and 'foo\x0cbar' (exact) match because \x0c is not a word char (token boundary allows).
        """
        diff_content = """diff --git a/src/example.py b/src/example.py
index 123..456 100644
--- a/src/example.py
+++ b/src/example.py
@@ -1,2 +1,2 @@
 def f():
     foo\x0cbar
"""
        diff = Diff(content=diff_content)
        findings = [
            Finding(
                file="src/example.py", line=2, severity="high", claim="Test", evidence="foo\n"
            ),  # Trailing \n -> single line 'foo'
            Finding(
                file="src/example.py", line=2, severity="high", claim="Test", evidence="foo\x0cbar"
            ),  # Full line with form feed
        ]

        from review_graph.state import keep_grounded

        grounded = keep_grounded(findings, diff)
        # Both match: 'foo\n' (processed to 'foo' for matching) and 'foo\x0cbar' (exact)
        # '\x0c' is not a word char, so 'foo' matches at start of 'foo\x0cbar' (G3+G5)
        assert len(grounded) == 2, (
            f"Expected 2 (both match), got {len(grounded)}: {[f.evidence for f in grounded]}"
        )
        evidences = {f.evidence for f in grounded}
        assert "foo\n" in evidences
        assert "foo\x0cbar" in evidences

    def test_D4_R1_6_empty_line_first_or_last_matches_only_empty(self):
        """D4-R1-6: Empty line as first or last in evidence only matches empty diff line.

        G4: Empty line in any position (including first/last) matches exactly empty diff line.
        G6: line is where evidence starts.
        """
        # Diff has empty line at line 2 (proper unified diff: empty context line is " \n")
        # Use list join to preserve trailing space on empty line (ruff removes it in triple-quoted strings)
        diff_content = (
            "\n".join(
                [
                    "diff --git a/src/example.py b/src/example.py",
                    "index 123..456 100644",
                    "--- a/src/example.py",
                    "+++ b/src/example.py",
                    "@@ -1,4 +1,4 @@",
                    " def f():",
                    " ",  # Empty context line with space prefix
                    "     return 1",
                    "",  # Ensure trailing newline
                ]
            )
            + "\n"
        )
        diff = Diff(content=diff_content)
        # Verify empty line is parsed
        hunks = diff._file_hunks["src/example.py"]
        assert len(hunks) == 3, f"Expected 3 lines, got {len(hunks)}: {hunks}"
        assert hunks[1] == (2, ""), f"Line 2 should be empty, got: {hunks[1]}"

        findings = [
            # Empty line FIRST in evidence - starts at line 2 (the empty line)
            Finding(
                file="src/example.py",
                line=2,
                severity="high",
                claim="Test",
                evidence="\n    return 1",
            ),
            # Empty line LAST in evidence - starts at line 1, evidence "def f():\n\n" -> ["def f():", ""] (trailing \n removed, then split)
            Finding(
                file="src/example.py",
                line=1,
                severity="high",
                claim="Test",
                evidence="def f():\n\n",
            ),
        ]

        from review_graph.state import keep_grounded

        grounded = keep_grounded(findings, diff)
        assert len(grounded) == 2, (
            f"Both should match empty line in diff, got {len(grounded)}: {[f.evidence for f in grounded]}"
        )

        # Now test with diff that has NO empty line
        diff_content2 = """diff --git a/src/example.py b/src/example.py
index 123..456 100644
--- a/src/example.py
+++ b/src/example.py
@@ -1,3 +1,3 @@
 def f():
     x = 1
     return 1
"""
        diff2 = Diff(content=diff_content2)
        findings2 = [
            # Empty line first - starts at line 1 (which is "def f():", not empty)
            Finding(
                file="src/example.py", line=1, severity="high", claim="Test", evidence="\n    x = 1"
            ),
            # Empty line last - starts at line 1, evidence "def f():\n\n" -> ["def f():", ""], last line empty
            Finding(
                file="src/example.py",
                line=1,
                severity="high",
                claim="Test",
                evidence="def f():\n\n",
            ),
        ]
        grounded2 = keep_grounded(findings2, diff2)
        assert len(grounded2) == 0, (
            f"Empty line in evidence should not match non-empty diff line, got: {[f.evidence for f in grounded2]}"
        )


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


def test_D4_R1_6_whitespace_only_edge_lines_match_exactly():
    """D4-R1-6 (G4): a whitespace-only first or last evidence line needs exact equality."""
    diff_content = (
        "diff --git a/src/w.py b/src/w.py\n"
        "--- a/src/w.py\n"
        "+++ b/src/w.py\n"
        "@@ -1,3 +1,3 @@\n"
        " def f():\n"
        "     return 1\n"
        "     y = 2\n"
    )
    diff = Diff(content=diff_content)
    assert not diff.contains("src/w.py", "    return 1\n  ", 2)
    assert not diff.contains("src/w.py", "  \n    return 1", 1)
