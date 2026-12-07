"""Typed state for the review graph."""

from __future__ import annotations

import functools
import re
from dataclasses import dataclass, field
from typing import Literal


@dataclass(frozen=True)
class Finding:
    """A single review finding with grounded evidence."""

    file: str
    line: int
    severity: Literal["low", "medium", "high", "critical"]
    claim: str
    evidence: str

    def __post_init__(self):
        if not self.file:
            raise ValueError("file cannot be empty")
        if self.line < 1:
            raise ValueError("line must be >= 1")
        if not self.claim:
            raise ValueError("claim cannot be empty")
        if not self.evidence:
            raise ValueError("evidence cannot be empty")


@dataclass(frozen=True)
class Diff:
    """A parsed diff with helper for evidence checking."""

    content: str

    @functools.cached_property
    def _file_hunks(self) -> dict[str, list[tuple[int, str]]]:
        """Parse diff into file -> list of (line_number, line_content)."""
        hunks: dict[str, list[tuple[int, str]]] = {}
        current_file: str | None = None
        current_line = 0

        for line in self.content.splitlines(keepends=True):
            if line.startswith("+++ ") and not line.startswith("+++ /dev/null"):
                current_file = line[4:].strip()
                if current_file.startswith("b/"):
                    current_file = current_file[2:]
                hunks[current_file] = []
                current_line = 0
            elif line.startswith("@@ "):
                # Parse hunk header: @@ -old_start,old_count +new_start,new_count @@
                match = re.match(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,\d+)? @@", line)
                if match and current_file:
                    current_line = int(match.group(1))
            elif current_file and not line.startswith(("--- ", "+++ ")):
                # Only count added or context lines for line numbers
                if line.startswith(("+", " ")):
                    hunks[current_file].append((current_line, line[1:].rstrip("\n")))
                    current_line += 1
                # Removed lines (-) don't advance new file line number

        return hunks

    def contains(self, file: str, evidence: str, line: int | None = None) -> bool:
        """Check if evidence is a literal excerpt of the diff for the given file.

        Args:
            file: The file path to search in.
            evidence: The evidence string to find. Must be at least 2 characters.
            line: Optional line number to restrict the search. If provided, evidence
                  must be found at exactly this line number.

        Returns:
            True if evidence is found as a contiguous substring in the diff lines
            for the given file (and at the given line if specified).
        """
        if file not in self._file_hunks:
            return False
        if len(evidence) < 2:
            return False

        # Handle multi-line evidence by splitting and searching across consecutive lines
        evidence_lines = evidence.splitlines()
        if len(evidence_lines) == 1:
            # Single-line evidence: search within individual lines
            for line_num, line_content in self._file_hunks[file]:
                if line is not None and line_num != line:
                    continue
                if evidence in line_content:
                    return True
            return False
        else:
            # Multi-line evidence: search across consecutive lines
            for i, (line_num, _line_content) in enumerate(self._file_hunks[file]):
                if line is not None and line_num != line:
                    continue
                # Check if the sequence of lines matches starting from this position
                if i + len(evidence_lines) > len(self._file_hunks[file]):
                    continue
                match = True
                for j, ev_line in enumerate(evidence_lines):
                    _, candidate_line = self._file_hunks[file][i + j]
                    if ev_line == "":
                        # Empty evidence line must match exactly an empty diff line
                        if candidate_line != "":
                            match = False
                            break
                    elif ev_line.strip() == "":
                        # Whitespace-only evidence line must match an empty diff line
                        # (not just be a substring of a non-empty line)
                        if candidate_line != "":
                            match = False
                            break
                    elif ev_line not in candidate_line:
                        match = False
                        break
                if match:
                    return True
            return False


@dataclass
class ReviewState:
    """State passed through the review graph."""

    diff: Diff
    thread_id: str
    findings: list[Finding] = field(default_factory=list)
    decisions: dict[str, str] = field(default_factory=dict)  # node -> decision
    metrics: dict[str, dict] = field(default_factory=dict)  # node -> {attempts, latency_ms, tokens}
    human_decision: Literal["approve", "reject"] | None = None
    report: str | None = None


def keep_grounded(findings: list[Finding], diff: Diff) -> list[Finding]:
    """Drop findings whose evidence is not a literal excerpt of the diff.

    Evidence must:
    - Be at least 2 characters long
    - Exist as a contiguous substring in the diff for the given file
    - Match at the Finding's line number (if the line exists in the diff)
    """
    return [f for f in findings if diff.contains(f.file, f.evidence, f.line)]
