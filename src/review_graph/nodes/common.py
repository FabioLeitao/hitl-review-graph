"""Shared model-node validation and retry logic."""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from review_graph.model import Provider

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
