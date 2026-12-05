"""Typed state for the review graph."""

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
    _file_hunks: dict[str, list[tuple[int, str]]] = field(init=False, repr=False)

    def __post_init__(self):
        object.__setattr__(self, "_file_hunks", self._parse())

    def _parse(self) -> dict[str, list[tuple[int, str]]]:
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
                import re

                match = re.match(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,\d+)? @@", line)
                if match and current_file:
                    current_line = int(match.group(1))
            elif current_file and not line.startswith(("--- ", "+++ ")):
                # Only count added or context lines for line numbers
                if line.startswith(("+", " ")):
                    hunks[current_file].append((current_line, line[1:].rstrip("\n")))
                    current_line += 1
                elif line.startswith("-"):
                    # Removed line doesn't advance new file line number
                    pass

        return hunks

    def contains(self, file: str, evidence: str) -> bool:
        """Check if evidence is a literal excerpt of the diff for the given file."""
        if file not in self._file_hunks:
            return False
        for _, line_content in self._file_hunks[file]:
            if evidence in line_content:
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

    # LangGraph checkpoint fields
    __checkpoint_ns: str = field(default="", init=False, repr=False)
    __checkpoint_id: str | None = field(default=None, init=False, repr=False)


def keep_grounded(findings: list[Finding], diff: Diff) -> list[Finding]:
    """Drop findings whose evidence is not a literal excerpt of the diff."""
    return [f for f in findings if diff.contains(f.file, f.evidence)]
