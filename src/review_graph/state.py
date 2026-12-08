"""Typed state for the review graph."""

from __future__ import annotations

import functools
import re
from dataclasses import dataclass, field, replace
from typing import Literal

LINE_TOLERANCE = 3
DropReason = Literal[
    "file_not_in_diff",
    "evidence_too_short",
    "evidence_not_in_diff",
    "line_out_of_tolerance",
    "ambiguous_anchor",
]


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


def _evidence_lines(evidence: str) -> list[str] | None:
    """G1/G2: the evidence split on '\\n', or None when G1 refuses it."""
    raise NotImplementedError


@dataclass(frozen=True)
class Diff:
    """A parsed diff with helper for evidence checking."""

    content: str

    @functools.cached_property
    def _file_hunks(self) -> dict[str, list[tuple[int, str]]]:
        """Parse diff into file -> list of (line_number, line_content).

        Splits only on '\n' (not splitlines) to preserve form feed and other
        characters within lines, per G2.
        """
        hunks: dict[str, list[tuple[int, str]]] = {}
        current_file: str | None = None
        current_line = 0

        # Split only on '\n', keeping the delimiter
        lines = self.content.split("\n")
        for i, line in enumerate(lines):
            # Add back the '\n' except for the last line if it doesn't end with '\n'
            if i < len(lines) - 1 or self.content.endswith("\n"):
                line = line + "\n"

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

        Implements G1-G6 from the design spec (Regra de Evidência):
        - G1: Evidence must have at least 2 non-whitespace characters after strip()
        - G2: Split evidence only on '\n' (not splitlines)
        - G3: Single-line evidence: substring of diff line, with token boundary (G5)
        - G4: Multi-line evidence: first=suffix, middle=exact, last=prefix; empty lines exact
        - G5: Token boundary - word chars at edges must not be adjacent to word chars in diff
        - G6: Line number is where evidence starts
        """
        if file not in self._file_hunks:
            return False

        # G1: Minimum content after strip
        if len(evidence.strip()) < 2:
            return False

        # G2: Split only on '\n'
        evidence_lines = evidence.split("\n")
        # Remove trailing empty line from split if evidence ends with '\n'
        if evidence_lines and evidence_lines[-1] == "" and evidence.endswith("\n"):
            evidence_lines = evidence_lines[:-1]

        hunks = self._file_hunks[file]

        if len(evidence_lines) == 1:
            # G3: Single-line evidence
            ev = evidence_lines[0]
            for line_num, line_content in hunks:
                if line is not None and line_num != line:
                    continue
                if self._single_line_match(ev, line_content):
                    return True
            return False
        else:
            # G4: Multi-line evidence
            for i, (line_num, _line_content) in enumerate(hunks):
                if line is not None and line_num != line:
                    continue
                if i + len(evidence_lines) > len(hunks):
                    continue
                match = True
                for j, ev_line in enumerate(evidence_lines):
                    _, candidate_line = hunks[i + j]
                    if j == 0:
                        # First line: suffix match (endswith), but empty line matches exactly
                        if ev_line.strip() == "":
                            if candidate_line != ev_line:
                                match = False
                                break
                        elif not candidate_line.endswith(ev_line):
                            match = False
                            break
                        # G5: Token boundary at start of first line
                        if ev_line and self._is_word_char(ev_line[0]):
                            # Check char before match in candidate
                            match_start = len(candidate_line) - len(ev_line)
                            if match_start > 0 and self._is_word_char(
                                candidate_line[match_start - 1]
                            ):
                                match = False
                                break
                    elif j == len(evidence_lines) - 1:
                        # Last line: prefix match (startswith), but empty line matches exactly
                        if ev_line.strip() == "":
                            if candidate_line != ev_line:
                                match = False
                                break
                        elif not candidate_line.startswith(ev_line):
                            match = False
                            break
                        # G5: Token boundary at end of last line
                        if ev_line and self._is_word_char(ev_line[-1]):
                            # Check char after match in candidate
                            if len(ev_line) < len(candidate_line) and self._is_word_char(
                                candidate_line[len(ev_line)]
                            ):
                                match = False
                                break
                    else:
                        # Middle lines: exact match
                        if ev_line == "":
                            # Empty line must match exactly
                            if candidate_line != "":
                                match = False
                                break
                        elif ev_line != candidate_line:
                            match = False
                            break
                if match:
                    return True
            return False

    def anchor_lines(self, file: str, evidence: str) -> list[int]:
        """Lines, ascending, where the evidence starts and matches by G1-G5; [] if none.

        Reuses ``contains`` line by line, so G1-G5 live in one place.
        """
        hunks = self._file_hunks.get(file, [])
        lines = sorted({line_num for line_num, _ in hunks})
        return [n for n in lines if self.contains(file, evidence, n)]

    @staticmethod
    def _match_at(hunks: list[tuple[int, str]], i: int, evidence_lines: list[str]) -> bool:
        """G3/G4/G5: whether the evidence matches starting at index ``i`` of ``hunks``."""
        raise NotImplementedError

    def _is_word_char(self, c: str) -> bool:
        """Check if character is a word character (alphanumeric or underscore)."""
        return c.isalnum() or c == "_"

    def _single_line_match(self, evidence: str, line_content: str) -> bool:
        """Check if single-line evidence matches with token boundary (G3 + G5)."""
        # Find all occurrences of evidence in line_content
        start = 0
        while True:
            idx = line_content.find(evidence, start)
            if idx == -1:
                return False
            # G5: Token boundary check
            # Check char before
            if (
                idx > 0
                and self._is_word_char(evidence[0])
                and self._is_word_char(line_content[idx - 1])
            ):
                start = idx + 1
                continue
            # Check char after
            end_idx = idx + len(evidence)
            if (
                end_idx < len(line_content)
                and self._is_word_char(evidence[-1])
                and self._is_word_char(line_content[end_idx])
            ):
                start = idx + 1
                continue
            return True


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
    """Keep the grounded findings (G1-G7), with the line re-anchored: ``ground(...).kept``."""
    return ground(findings, diff).kept


@dataclass(frozen=True)
class GroundingResult:
    """Outcome of G7 for a list of findings (never stored in the graph state)."""

    kept: list[Finding]
    reanchored: list[dict]
    dropped: list[dict]


def ground(findings: list[Finding], diff: Diff, tolerance: int = LINE_TOLERANCE) -> GroundingResult:
    """Apply G1-G7: keep, re-anchor or drop each finding (docs/desenho/I3.md, item 1).

    The dropped summaries carry no evidence text and no claim, only its length.
    """
    kept: list[Finding] = []
    reanchored: list[dict] = []
    dropped: list[dict] = []

    def drop(finding: Finding, reason: DropReason, matches: list[int]) -> None:
        dropped.append(
            {
                "file": finding.file,
                "line": finding.line,
                "severity": finding.severity,
                "reason": reason,
                "evidence_len": len(finding.evidence),
                "matches_at": matches,
            }
        )

    for finding in findings:
        if finding.file not in diff._file_hunks:
            drop(finding, "file_not_in_diff", [])
            continue
        if len(finding.evidence.strip()) < 2:
            drop(finding, "evidence_too_short", [])
            continue
        matches = diff.anchor_lines(finding.file, finding.evidence)
        if not matches:
            drop(finding, "evidence_not_in_diff", [])
            continue
        if finding.line in matches:
            kept.append(finding)
            continue
        distance = min(abs(m - finding.line) for m in matches)
        if distance > tolerance:
            drop(finding, "line_out_of_tolerance", matches)
            continue
        nearest = [m for m in matches if abs(m - finding.line) == distance]
        if len(nearest) > 1:
            drop(finding, "ambiguous_anchor", matches)
            continue
        kept.append(replace(finding, line=nearest[0]))
        reanchored.append({"file": finding.file, "line_reported": finding.line, "line": nearest[0]})

    return GroundingResult(kept=kept, reanchored=reanchored, dropped=dropped)
