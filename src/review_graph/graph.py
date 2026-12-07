"""Review graph definition using LangGraph.

This module imports Finding, Diff, keep_grounded from review_graph.state
as required by the design spec (docs/desenho/4.md).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import StateGraph
from langgraph.graph.state import CompiledStateGraph
from langgraph.types import interrupt

# Import from state
from review_graph.state import Diff, Finding, keep_grounded


# LangGraph compatible ReviewState - extends the one from state.py
# We need this wrapper because LangGraph needs a mutable dataclass
@dataclass
class ReviewState:
    """State passed through the review graph."""

    diff: Diff
    thread_id: str
    findings: list = field(default_factory=list)
    decisions: dict = field(default_factory=dict)  # node -> decision
    metrics: dict = field(default_factory=dict)  # node -> {attempts, latency_ms, tokens}
    human_decision: Literal["approve", "reject"] | None = None
    report: str | None = None
    mcp_tool_calls: list = field(default_factory=list)


__all__ = [
    "Finding",
    "Diff",
    "keep_grounded",
    "ReviewState",
    "create_review_graph",
    "SqliteSaver",
    "validate_response",
]


def create_review_graph(
    checkpointer=None, model=None, diff_path: str | None = None
) -> CompiledStateGraph:
    """Create and compile the review graph.

    Args:
        checkpointer: Optional SqliteSaver for checkpointing state across runs.
        model: Optional injectable model provider.
        diff_path: Optional path to diff file for MCP tool access.
    """
    builder = StateGraph(ReviewState)

    # Define nodes
    builder.add_node("load_diff", load_diff_node)
    from review_graph.nodes.common import make_model_node

    if model is None:
        builder.add_node("reviewer", reviewer_node)
        builder.add_node("security", security_node)
        builder.add_node("adversarial", adversarial_node)
    else:

        def model_node(name: str):
            provider_node = make_model_node(name, model, diff_path)

            def run(state: ReviewState) -> dict:
                return provider_node(state)

            return run

        builder.add_node("reviewer", model_node("reviewer"))
        builder.add_node("security", model_node("security"))
        builder.add_node("adversarial", model_node("adversarial"))
    builder.add_node("human_gate", human_gate_node)
    builder.add_node("write_report", write_report_node)

    # Define edges
    builder.set_entry_point("load_diff")
    builder.add_edge("load_diff", "reviewer")
    builder.add_edge("reviewer", "security")
    builder.add_edge("security", "adversarial")
    builder.add_edge("adversarial", "human_gate")

    # human_gate conditionally routes to write_report or ends
    builder.add_conditional_edges(
        "human_gate",
        route_from_human_gate,
        ["write_report", "__end__"],
    )

    return builder.compile(checkpointer=checkpointer)


def load_diff_node(state: ReviewState) -> ReviewState:
    """Load diff content into state if not already loaded."""
    return state


def reviewer_node(state: ReviewState) -> ReviewState:
    """First reviewer node - checks for code issues."""
    return state


def security_node(state: ReviewState) -> ReviewState:
    """Security node - checks for security issues."""
    return state


def adversarial_node(state: ReviewState) -> ReviewState:
    """Adversarial node - tries to break the code."""
    return state


def human_gate_node(state: ReviewState) -> ReviewState:
    """Human-in-the-loop gate - interrupts waiting for approval/rejection."""
    decision = interrupt(
        {"prompt": "Approve or reject this review?", "options": ["approve", "reject"]}
    )
    state.human_decision = decision
    return state


def route_from_human_gate(state: ReviewState) -> str:
    """Route from human_gate based on decision."""
    if state.human_decision == "approve":
        return "write_report"
    elif state.human_decision == "reject":
        return "__end__"
    else:
        return "human_gate"


def write_report_node(state: ReviewState) -> ReviewState:
    """Write the final report from findings."""
    grounded_findings = keep_grounded(state.findings, state.diff)

    report_lines = ["# Code Review Report\n"]
    if grounded_findings:
        for finding in grounded_findings:
            report_lines.append(f"## {finding.severity.upper()}: {finding.claim}")
            report_lines.append(f"File: {finding.file}:{finding.line}")
            report_lines.append(f"Evidence: ```\n{finding.evidence}\n```")
            report_lines.append("")
    else:
        report_lines.append("No valid findings to report.")

    if state.decisions:
        report_lines.append("\n## Node status")
        for node, status in state.decisions.items():
            report_lines.append(f"- {node}: {status} (attempts: {state.metrics[node]['attempts']})")

    state.report = "\n".join(report_lines)
    return state


def validate_response(response: dict) -> tuple[bool, str | None]:
    """Validate the model response against the expected schema.

    Expected schema:
    {
        "findings": [{"file": "str", "line": int, "severity": "low|medium|high|critical",
                      "claim": "str", "evidence": "str"}, ...]
    }

    Returns:
        (is_valid, error_message)
    """
    if not isinstance(response, dict):
        return False, "Response must be a dictionary"

    if "findings" not in response:
        return False, "Response must contain 'findings' key"

    findings = response.get("findings")
    if not isinstance(findings, list):
        return False, "'findings' must be a list"

    for i, finding in enumerate(findings):
        if not isinstance(finding, dict):
            return False, f"Finding {i} must be a dictionary"

        required_fields = {"file", "line", "severity", "claim", "evidence"}
        missing = required_fields - set(finding.keys())
        if missing:
            return False, f"Finding {i} missing required fields: {missing}"

        if not isinstance(finding.get("file"), str) or not finding.get("file"):
            return False, f"Finding {i}: 'file' must be a non-empty string"

        line_val = finding.get("line")
        if not isinstance(line_val, int) or line_val < 1:
            return False, f"Finding {i}: 'line' must be an integer >= 1"

        if finding.get("severity") not in {"low", "medium", "high", "critical"}:
            return False, f"Finding {i}: 'severity' must be one of low, medium, high, critical"

        if not isinstance(finding.get("claim"), str) or not finding.get("claim"):
            return False, f"Finding {i}: 'claim' must be a non-empty string"

        if not isinstance(finding.get("evidence"), str) or not finding.get("evidence"):
            return False, f"Finding {i}: 'evidence' must be a non-empty string"

    return True, None
