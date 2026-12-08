"""The review report as a pure function, shared by ``review show`` and the approve (ADR-016)."""

from __future__ import annotations

from review_graph.state import Diff, Finding


def render_report(
    findings: list[Finding], diff: Diff, decisions: dict[str, str], metrics: dict[str, dict]
) -> str:
    """The ``.md`` text: grounded findings, deduplicated by (file, line, evidence)."""
    raise NotImplementedError
