"""Shared model-node validation and retry logic."""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from review_graph.model import Provider
from review_graph.state import Finding, keep_grounded

MAX_ATTEMPTS = 2


class FindingModel(BaseModel):
    model_config = ConfigDict(extra="ignore")

    file: str = Field(min_length=1)
    line: int = Field(ge=1)
    severity: Literal["low", "medium", "high", "critical"]
    claim: str = Field(min_length=1)
    evidence: str = Field(min_length=1)


class NodeResponse(BaseModel):
    model_config = ConfigDict(extra="ignore")

    findings: list[FindingModel]
    decision: str | None = None


@dataclass(frozen=True)
class NodeOutcome:
    status: Literal["ok", "inconclusive"]
    findings: list[FindingModel]
    attempts: int
    latency_ms: int
    error: str | None


def call_node_model(
    node: str,
    prompt: str,
    model: Provider,
    clock: Callable[[], float] = time.perf_counter,
) -> NodeOutcome:
    """Call a provider at most twice and validate each response."""
    total_latency = 0.0
    error: str | None = None
    for attempt in range(1, MAX_ATTEMPTS + 1):
        started = clock()
        try:
            response = model(node, prompt)
            outcome = NodeResponse.model_validate_json(response)
            total_latency += (clock() - started) * 1000
            return NodeOutcome(
                status="ok",
                findings=outcome.findings,
                attempts=attempt,
                latency_ms=round(total_latency),
                error=None,
            )
        except Exception as exc:
            total_latency += (clock() - started) * 1000
            error = str(exc)

    return NodeOutcome(
        status="inconclusive",
        findings=[],
        attempts=MAX_ATTEMPTS,
        latency_ms=round(total_latency),
        error=error,
    )


def make_model_node(name: str, model: Provider | None) -> Callable[[Any], dict]:
    """Build a graph node backed by an optional model provider."""
    if model is None:
        return lambda state: {}

    def node(state: Any) -> dict:
        diff = state.diff
        prompt = (
            f"You are the {name} reviewer. Return JSON matching this schema: "
            f"{NodeResponse.model_json_schema()}\n\nDiff:\n{diff.content}"
        )
        outcome = call_node_model(name, prompt, model)
        findings = [Finding(**finding.model_dump()) for finding in outcome.findings]
        kept = keep_grounded(findings, diff)
        decisions = {**state.decisions, name: outcome.status}
        metrics = {
            **state.metrics,
            name: {
                "attempts": outcome.attempts,
                "latency_ms": outcome.latency_ms,
                "tokens": None,
                "kept": len(kept),
                "dropped": len(outcome.findings) - len(kept),
            },
        }
        return {
            "findings": state.findings + kept,
            "decisions": decisions,
            "metrics": metrics,
        }

    return node
