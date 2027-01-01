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
    # G1: Minimum content after strip
    if len(evidence.strip()) < 2:
        return None
    # G2: Split only on '\n'; drop the trailing empty line if evidence ends with '\n'
    evidence_lines = evidence.split("\n")
    if evidence_lines and evidence_lines[-1] == "" and evidence.endswith("\n"):
        evidence_lines = evidence_lines[:-1]
    return evidence_lines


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
        # Lines the current hunk still owes, from its header. While any is left, a line is
        # content, even one that looks like a header ("+++ x" is the added line "++ x").
        old_left = new_left = 0

        for line in self.content.removesuffix("\n").split("\n"):
            if line.startswith("diff --git "):
                # Never hunk content, which starts with "+", "-", " " or "\\".
                current_file = None
                old_left = new_left = 0
                continue
            if old_left <= 0 and new_left <= 0:
                if line.startswith("+++ "):
                    current_file = None
                    if not line.startswith("+++ /dev/null"):
                        current_file = line[4:].strip().removeprefix("b/")
                        hunks[current_file] = []
                        current_line = 0
                    continue
                if line.startswith("--- "):
                    continue
            match = re.match(r"^@@ -\d+(?:,(\d+))? \+(\d+)(?:,(\d+))? @@", line)
            if match:
                current_line = int(match.group(2))
                old_left = int(match.group(1) or 1)
                new_left = int(match.group(3) or 1)
                continue
            if line.startswith("-"):
                old_left -= 1
            elif line.startswith(("+", " ")):
                new_left -= 1
                if line.startswith(" "):
                    old_left -= 1
                if current_file:
                    hunks[current_file].append((current_line, line[1:]))
                    current_line += 1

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
        evidence_lines = _evidence_lines(evidence)
        if evidence_lines is None:
            return False
        hunks = self._file_hunks[file]
        return any(
            (line is None or hunks[i][0] == line) and Diff._match_at(hunks, i, evidence_lines)
            for i in range(len(hunks))
        )

    def anchor_lines(self, file: str, evidence: str) -> list[int]:
        """Lines, ascending, where the evidence starts and matches by G1-G5; [] if none.

        One pass over the file's lines; G1-G5 live in ``_evidence_lines`` and ``_match_at``.
        """
        hunks = self._file_hunks.get(file, [])
        evidence_lines = _evidence_lines(evidence)
        if evidence_lines is None:
            return []
        return sorted(
            {hunks[i][0] for i in range(len(hunks)) if Diff._match_at(hunks, i, evidence_lines)}
        )

    @staticmethod
    def _match_at(hunks: list[tuple[int, str]], i: int, evidence_lines: list[str]) -> bool:
        """G3/G4/G5: whether the evidence matches starting at index ``i`` of ``hunks``."""
        if len(evidence_lines) == 1:
            # G3: single-line evidence
            return Diff._single_line_match(evidence_lines[0], hunks[i][1])
        # G4: multi-line evidence
        if i + len(evidence_lines) > len(hunks):
            return False
        last = len(evidence_lines) - 1
        for j, ev_line in enumerate(evidence_lines):
            candidate_line = hunks[i + j][1]
            if j == 0:
                # First line: suffix match (endswith), but empty line matches exactly
                if ev_line.strip() == "":
                    if candidate_line != ev_line:
                        return False
                elif not candidate_line.endswith(ev_line):
                    return False
                # G5: Token boundary at start of first line
                if ev_line and Diff._is_word_char(ev_line[0]):
                    match_start = len(candidate_line) - len(ev_line)
                    if match_start > 0 and Diff._is_word_char(candidate_line[match_start - 1]):
                        return False
            elif j == last:
                # Last line: prefix match (startswith), but empty line matches exactly
                if ev_line.strip() == "":
                    if candidate_line != ev_line:
                        return False
                elif not candidate_line.startswith(ev_line):
                    return False
                # G5: Token boundary at end of last line
                if (
                    ev_line
                    and Diff._is_word_char(ev_line[-1])
                    and len(ev_line) < len(candidate_line)
                    and Diff._is_word_char(candidate_line[len(ev_line)])
                ):
                    return False
            elif ev_line != candidate_line:
                # Middle lines: exact match (an empty line must be empty)
                return False
        return True

    @staticmethod
    def _is_word_char(c: str) -> bool:
        """Check if character is a word character (alphanumeric or underscore)."""
        return c.isalnum() or c == "_"

    @staticmethod
    def _single_line_match(evidence: str, line_content: str) -> bool:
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
                and Diff._is_word_char(evidence[0])
                and Diff._is_word_char(line_content[idx - 1])
            ):
                start = idx + 1
                continue
            # Check char after
            end_idx = idx + len(evidence)
            if (
                end_idx < len(line_content)
                and Diff._is_word_char(evidence[-1])
                and Diff._is_word_char(line_content[end_idx])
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


def file_for_telemetry(file: str, diff: Diff) -> dict:
    """``{"file": file}`` for a file of the diff, else ``{"file": None, "file_len": n}``.

    A ``file`` outside the diff is free text from the model and never goes to the
    telemetry; only its length does (ADR-015).
    """
    if file in diff._file_hunks:
        return {"file": file}
    return {"file": None, "file_len": len(file)}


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
                **file_for_telemetry(finding.file, diff),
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
