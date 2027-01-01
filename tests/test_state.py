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
        " def f():  \n"
        "     return 1\n"
        "     y = 2\n"
    )
    diff = Diff(content=diff_content)
    assert diff.contains("src/w.py", "def f():  \n    return 1", 1)
    assert not diff.contains("src/w.py", "    return 1\n  ", 2)
    assert not diff.contains("src/w.py", "  \n    return 1", 1)


# ---------------------------------------------------------------- I3: G7


def _g7_diff() -> Diff:
    """One-file diff, new-file lines 1..20, with known anchors.

    - 3: ``x = 10`` (G5 trap for ``x = 1``)
    - 5-6: multi-line block ``def helper():`` / ``    pass_value = 6``
    - 8 and 15: ``x = 1``
    - 10 and 12: ``return x``
    - 14: the secret
    """
    special = {
        3: "x = 10",
        5: "def helper():",
        6: "    pass_value = 6",
        8: "x = 1",
        10: "return x",
        12: "return x",
        14: 'secret = "abc-123-hardcoded"',
        15: "x = 1",
    }
    body = "".join(f"+{special.get(n, f'v{n:02d} = {n}')}\n" for n in range(1, 21))
    return Diff(
        "diff --git a/src/m.py b/src/m.py\n--- /dev/null\n+++ b/src/m.py\n@@ -0,0 +1,20 @@\n" + body
    )


def _f(line: int, evidence: str, file: str = "src/m.py") -> Finding:
    return Finding(file=file, line=line, severity="high", claim="claim text", evidence=evidence)


SECRET_EVIDENCE = 'secret = "abc-123-hardcoded"'


class TestGroundingG7:
    """D-I3-7 a D-I3-12 (docs/desenho/I3.md, item 1)."""

    @pytest.mark.parametrize("reported", [13, 17])
    def test_D_I3_7_reanchors_within_tolerance(self, reported):
        """D-I3-7: evidence starting at 14, reported 13 or 17 -> kept with line 14."""
        from review_graph.state import ground

        result = ground([_f(reported, SECRET_EVIDENCE)], _g7_diff())

        assert [f.line for f in result.kept] == [14]
        assert result.reanchored == [{"file": "src/m.py", "line_reported": reported, "line": 14}]
        assert result.dropped == []

    def test_D_I3_7_exact_line_is_kept_unchanged(self):
        """D-I3-7 (G7.4): reported line in M -> kept, not re-anchored."""
        from review_graph.state import ground

        result = ground([_f(14, SECRET_EVIDENCE)], _g7_diff())

        assert [f.line for f in result.kept] == [14]
        assert result.reanchored == []
        assert result.dropped == []

    def test_D_I3_8_out_of_tolerance_is_dropped(self):
        """D-I3-8: distance 4 -> dropped, line_out_of_tolerance, matches_at [14]."""
        from review_graph.state import ground

        result = ground([_f(18, SECRET_EVIDENCE)], _g7_diff())

        assert result.kept == []
        assert result.reanchored == []
        assert result.dropped == [
            {
                "file": "src/m.py",
                "line": 18,
                "severity": "high",
                "reason": "line_out_of_tolerance",
                "evidence_len": len(SECRET_EVIDENCE),
                "matches_at": [14],
            }
        ]

    def test_D_I3_9_tie_is_ambiguous(self):
        """D-I3-9: matches at 10 and 12, reported 11 -> ambiguous_anchor."""
        from review_graph.state import ground

        result = ground([_f(11, "return x")], _g7_diff())

        assert result.kept == []
        assert [d["reason"] for d in result.dropped] == ["ambiguous_anchor"]
        assert result.dropped[0]["matches_at"] == [10, 12]

    def test_D_I3_9_single_nearest_wins(self):
        """D-I3-9: matches at 10 and 12, reported 13 (distances 3 and 1) -> 12."""
        from review_graph.state import ground

        result = ground([_f(13, "return x")], _g7_diff())

        assert [f.line for f in result.kept] == [12]
        assert result.reanchored == [{"file": "src/m.py", "line_reported": 13, "line": 12}]

    def test_D_I3_10_drop_reasons_without_matches(self):
        """D-I3-10: file outside the diff, G1 and fabricated evidence."""
        from review_graph.state import ground

        findings = [
            _f(14, SECRET_EVIDENCE, file="src/other.py"),
            _f(14, " x"),
            _f(14, "this exact string does not exist in the diff"),
        ]
        result = ground(findings, _g7_diff())

        assert result.kept == []
        assert [d["reason"] for d in result.dropped] == [
            "file_not_in_diff",
            "evidence_too_short",
            "evidence_not_in_diff",
        ]
        assert all(d["matches_at"] == [] for d in result.dropped)
        assert all("evidence" not in d and "claim" not in d for d in result.dropped)

    def test_D_I3_11_multiline_anchor_is_first_line(self):
        """D-I3-11: multi-line evidence starting at 5, reported 4 -> line 5."""
        from review_graph.state import ground

        result = ground([_f(4, "def helper():\n    pass_value = 6")], _g7_diff())

        assert [f.line for f in result.kept] == [5]

    def test_D_I3_12_anchor_lines_sorted_and_token_bounded(self):
        """D-I3-12: ascending order; ``x = 1`` does not match ``x = 10`` (G5)."""
        diff = _g7_diff()

        assert diff.anchor_lines("src/m.py", "x = 1") == [8, 15]
        assert diff.anchor_lines("src/m.py", "return x") == [10, 12]
        assert diff.anchor_lines("src/m.py", "def helper():\n    pass_value = 6") == [5]
        assert diff.anchor_lines("src/m.py", "not here at all") == []
        assert diff.anchor_lines("src/other.py", "x = 1") == []

    def test_keep_grounded_is_ground_kept(self):
        """Item 1: keep_grounded == ground(...).kept, with the re-anchored line."""
        from review_graph.state import ground, keep_grounded

        findings = [_f(13, SECRET_EVIDENCE), _f(18, "return x")]

        kept = keep_grounded(findings, _g7_diff())

        assert kept == ground(findings, _g7_diff()).kept
        assert [f.line for f in kept] == [14]


# ---------------------------------------------------------------- I4.3

_I4_DIFF = Diff(
    "diff --git a/src/c.py b/src/c.py\n--- a/src/c.py\n+++ b/src/c.py\n@@ -0,0 +1,14 @@\n"
    "+token = read()\n"
    "+a = 1\n"
    "+    log(a)\n"
    "+a = 1\n"
    "+a = 1\n"
    "+def f(y):\n"
    "+    z = y + 1\n"
    "+    return z\n"
    "+\n"
    "+    done()\n"
    "+x = 10\n"
    "+x = 1\n"
    '+feed = "\fpage"\n'
    "+q\n"
)


def _synthetic_diff(rng, n_lines: int) -> tuple[Diff, list[str]]:
    alphabet = ["a", "b", "a b", "ab", " a", "b ", "", "a_b", "ba"]
    lines = [rng.choice(alphabet) for _ in range(n_lines)]
    body = "".join(f"+{line}\n" for line in lines)
    header = f"--- a/s.py\n+++ b/s.py\n@@ -0,0 +1,{n_lines} @@\n"
    return Diff(header + body), lines


class TestI4AnchorLines:
    """D-I4-15 e D-I4-16: anchor_lines linear, com o mesmo resultado (I4.3)."""

    @pytest.mark.parametrize(
        ("file", "evidence", "expected"),
        [
            ("src/c.py", "token = read()", [1]),
            ("src/c.py", "a = 1", [2, 4, 5]),
            ("src/c.py", "f(y):\n    z = y + 1\n    return", [6]),
            ("src/c.py", "return z\n\n    done", [8]),
            ("src/c.py", "x = 1", [12]),
            ("src/c.py", '"\fpage"', [13]),
            ("src/other.py", "a = 1", []),
            ("src/c.py", "q", []),
        ],
    )
    def test_D_I4_15_fixed_cases(self, file, evidence, expected):
        """D-I4-15 [guarda]: values recorded from `main` (383cf48) before the refactor."""
        assert _I4_DIFF.anchor_lines(file, evidence) == expected
        assert [n for n in range(0, 17) if _I4_DIFF.contains(file, evidence, n)] == expected

    def test_D_I4_16_anchor_lines_matches_contains_property(self):
        """D-I4-16 [guarda]: anchor_lines == the lines where contains(f, ev, n) holds."""
        import random

        rng = random.Random(20261208)
        for _ in range(200):
            diff, lines = _synthetic_diff(rng, rng.randint(1, 60))
            numbers = sorted({n for n, _ in diff._file_hunks["s.py"]})
            start = rng.randrange(len(lines))
            span = rng.randint(1, 3)
            evidence = "\n".join(lines[start : start + span]) or "a b"
            if rng.random() < 0.3:
                evidence = rng.choice(["a", "b", "a b", "ab", "ba"])
            expected = [n for n in numbers if diff.contains("s.py", evidence, n)]
            assert diff.anchor_lines("s.py", evidence) == expected, (lines, evidence)

    def test_D_I4_16_anchor_lines_is_linear(self, monkeypatch):
        """D-I4-16 [novo, custo]: at most one _match_at call per line, and no contains."""
        body = "".join(f"+value_{i} = {i}\n" for i in range(2000))
        diff = Diff(f"--- a/big.py\n+++ b/big.py\n@@ -0,0 +1,2000 @@\n{body}")
        calls = {"match_at": 0, "contains": 0}
        original_match_at = Diff._match_at
        original_contains = Diff.contains

        def counting_match_at(hunks, i, evidence_lines):
            calls["match_at"] += 1
            return original_match_at(hunks, i, evidence_lines)

        def spy_contains(self, *args, **kwargs):
            calls["contains"] += 1
            return original_contains(self, *args, **kwargs)

        monkeypatch.setattr(Diff, "_match_at", staticmethod(counting_match_at))
        monkeypatch.setattr(Diff, "contains", spy_contains)

        assert diff.anchor_lines("big.py", "value_7 = 7") == [8]
        assert calls["contains"] == 0, calls
        assert 0 < calls["match_at"] <= 2000, calls


# ---------------------------------------------------------------- I4.4

_AUTH_DIFF = Diff(
    "--- a/src/auth.py\n+++ b/src/auth.py\n@@ -0,0 +1,1 @@\n"
    '+secret_key = "sk-12345-hardcoded-secret"\n'
)


class TestI4FileForTelemetry:
    """D-I4-17 e D-I4-18: um `file` fora do diff não vai à telemetria (I4.4, ADR-015)."""

    def test_D_I4_17_file_for_telemetry(self):
        from review_graph.state import file_for_telemetry

        assert file_for_telemetry("src/auth.py", _AUTH_DIFF) == {"file": "src/auth.py"}
        assert file_for_telemetry("AKIA-not-a-file", _AUTH_DIFF) == {
            "file": None,
            "file_len": 15,
        }

    def test_D_I4_18_ground_drops_file_not_in_diff_without_its_text(self):
        from review_graph.state import ground

        finding = Finding(
            file="AKIA-not-a-file",
            line=1,
            severity="high",
            claim="leak",
            evidence='secret_key = "sk-12345-hardcoded-secret"',
        )

        dropped = ground([finding], _AUTH_DIFF).dropped

        assert len(dropped) == 1
        item = dropped[0]
        assert item["reason"] == "file_not_in_diff"
        assert item["file"] is None and item["file_len"] == len("AKIA-not-a-file")
        assert not any("AKIA" in str(value) for value in item.values()), item
