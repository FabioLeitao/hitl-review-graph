"""The review report as a pure function, shared by ``review show`` and the approve (ADR-016)."""

from __future__ import annotations

import re

from review_graph.state import Diff, Finding, keep_grounded

SEVERITY_ORDER = {"low": 0, "medium": 1, "high": 2, "critical": 3}
BACKTICK_RUN = re.compile(r"`+")
# Not splitlines: U+2028 must reach the escape of ``show`` (ADR-019).
LINE_BREAK = re.compile(r"\r\n|\r|\n")


def one_line(text: str) -> str:
    """Model text for a title or field line: each line break becomes a space (ADR-025)."""
    return LINE_BREAK.sub(" ", text)


def evidence_fence(evidence: str) -> str:
    """A fence longer than any backtick run of the evidence, at least three (ADR-020)."""
    longest = max((len(run) for run in BACKTICK_RUN.findall(evidence)), default=0)
    return "`" * max(3, longest + 1)


def render_report(
    findings: list[Finding], diff: Diff, decisions: dict[str, str], metrics: dict[str, dict]
) -> str:
    """The ``.md`` text: grounded findings, deduplicated by (file, line, evidence).

    The key uses the re-anchored line. Each group is one entry, in the order of its
    first finding, with the highest severity of the group, the claim of the first
    finding with that severity and, when the group has more than one finding,
    ``Reported: <n> times`` right after the ``File:`` line.
    """
    groups: dict[tuple[str, int, str], list[Finding]] = {}
    for finding in keep_grounded(findings, diff):
        groups.setdefault((finding.file, finding.line, finding.evidence), []).append(finding)

    report_lines = ["# Code Review Report\n"]
    if groups:
        for (file, line, evidence), group in groups.items():
            top = max(SEVERITY_ORDER[f.severity] for f in group)
            chosen = next(f for f in group if SEVERITY_ORDER[f.severity] == top)
            report_lines.append(f"## {chosen.severity.upper()}: {one_line(chosen.claim)}")
            report_lines.append(f"File: {one_line(file)}:{line}")
            if len(group) > 1:
                report_lines.append(f"Reported: {len(group)} times")
            fence = evidence_fence(evidence)
            report_lines.append(f"Evidence:\n{fence}\n{evidence}\n{fence}")
            report_lines.append("")
    else:
        report_lines.append("No valid findings to report.")

    if decisions:
        report_lines.append("\n## Node status")
        for node, status in decisions.items():
            details = [f"attempts: {metrics[node]['attempts']}"]
            if metrics[node].get("reason") is not None:
                details.append(f"reason: {metrics[node]['reason']}")
            if metrics[node].get("served_model") is not None:
                details.append(f"model: {one_line(metrics[node]['served_model'])}")
            report_lines.append(f"- {node}: {status} ({', '.join(details)})")

    return "\n".join(report_lines)
