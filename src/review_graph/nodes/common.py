"""Shared model-node validation and retry logic."""

from __future__ import annotations

import asyncio
import os
import re
import sys
import time
import unicodedata
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from review_graph.model import Provider, ProviderError
from review_graph.state import Finding, file_for_telemetry, ground

MAX_ATTEMPTS = 2
# Default MCP timeout in seconds, configurable via REVIEW_MCP_TIMEOUT env var
MCP_TIMEOUT = float(os.environ.get("REVIEW_MCP_TIMEOUT", "30.0"))

_FENCE = re.compile(r"\A```(?:json)?[ \t]*\r?\n(.*?)\r?\n?```\Z", re.DOTALL | re.IGNORECASE)


def strip_fence(response: str) -> str:
    """Remove one Markdown fence that wraps the whole response."""
    match = _FENCE.match(response.strip())
    return match.group(1) if match else response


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
    reason: str | None = None
    served_model: str | None = None
    response_shape: str | None = None
    response_len: int | None = None
    tokens: int | None = None


def read_diff_hunk_mcp(diff_path: str, file: str, line: int) -> str | None:
    """Call the MCP server's read_diff_hunk tool via stdio client."""
    return asyncio.run(_call_mcp_read_diff_hunk(diff_path, file, line))


class McpCallError(Exception):
    """The MCP tool returned isError or did not answer in time."""


async def _call_mcp_read_diff_hunk(diff_path: str, file: str, line: int) -> str | None:
    """Call the MCP server's read_diff_hunk tool via stdio client.

    Returns the hunk text, or None if not found. Raises McpCallError when the
    tool reports isError, the server fails or the deadline passes.
    """
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    params = StdioServerParameters(
        command=sys.executable,
        args=["-m", "review_graph.mcp_server", "--diff", diff_path],
    )

    error: str | None = None
    text: str | None = None
    try:
        # The deadline covers the server startup and the handshake too.
        async with asyncio.timeout(MCP_TIMEOUT):
            async with stdio_client(params) as (read, write):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    result = await session.call_tool("read_diff_hunk", {"file": file, "line": line})
                    if result.isError:
                        error = "read_diff_hunk returned an error"
                    elif result.content:
                        text = "".join(getattr(c, "text", "") for c in result.content)
    except TimeoutError:
        raise McpCallError("read_diff_hunk timed out") from None
    except ExceptionGroup as eg:
        # anyio wraps failures inside the client context in an ExceptionGroup.
        raise McpCallError(f"read_diff_hunk failed: {type(eg.exceptions[0]).__name__}") from None
    except Exception as exc:
        raise McpCallError(f"read_diff_hunk failed: {type(exc).__name__}") from None
    if error is not None:
        raise McpCallError(error)
    return text


def _last_tokens(model: Provider) -> int | None:
    """The provider's ``last_total_tokens`` if it is a non-negative int (bool excluded)."""
    value = getattr(model, "last_total_tokens", None)
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        return None
    return value


def classify_error(exc: Exception) -> str:
    """Closed category for a failed attempt; never the exception text (it may echo the diff)."""
    if isinstance(exc, ValidationError):
        return "invalid_json" if exc.errors()[0]["type"] == "json_invalid" else "schema_mismatch"
    if isinstance(exc, ProviderError):
        message = str(exc)
        status = message.removeprefix("HTTP ")
        if status != message:
            return f"http_{status}" if status.isdigit() else "http_error"
        if message == "unexpected error: TimeoutError":
            return "timeout"
        if message == "network error":
            return "network_error"
        if message == "redirect refused":
            return "redirect_refused"
        if message.startswith("invalid response format") or message == "null content in response":
            return "bad_response"
    return "unexpected_error"


def response_shape(response: str) -> str:
    """Closed category for the form of an unusable response; never its text."""
    text = response.strip()
    if not text:
        return "empty"
    if text.startswith("```"):
        return "fenced"
    if text[0] in "{[":
        return "json_like" if text[-1] in "}]" else "truncated"
    return "prose"


def _served_model(model: Provider) -> str | None:
    """The provider's ``last_model``, cut at 200, without control, format or line characters."""
    value = getattr(model, "last_model", None)
    if not isinstance(value, str):
        return None
    clean = "".join(
        ch for ch in value if unicodedata.category(ch)[0] != "C" and ch not in "\u2028\u2029"
    )
    return clean[:200] or None


def call_node_model(
    node: str,
    prompt: str,
    model: Provider,
    clock: Callable[[], float] = time.perf_counter,
) -> NodeOutcome:
    """Call a provider at most twice and validate each response.

    ``tokens`` sums the provider's reported tokens over every attempt, failed ones
    included; it is None when no attempt reported them.
    """
    total_latency = 0.0
    error: str | None = None
    reason: str | None = None
    shape: str | None = None
    length: int | None = None
    tokens: int | None = None

    def add_tokens() -> None:
        nonlocal tokens
        reported = _last_tokens(model)
        if reported is not None:
            tokens = (tokens or 0) + reported

    for attempt in range(1, MAX_ATTEMPTS + 1):
        started = clock()
        shape = length = None
        response = ""
        try:
            response = model(node, prompt)
            outcome = NodeResponse.model_validate_json(strip_fence(response))
            total_latency += (clock() - started) * 1000
            add_tokens()
            return NodeOutcome(
                status="ok",
                findings=outcome.findings,
                attempts=attempt,
                latency_ms=round(total_latency),
                error=None,
                reason=None,
                served_model=_served_model(model),
                tokens=tokens,
            )
        except Exception as exc:
            total_latency += (clock() - started) * 1000
            add_tokens()
            reason = classify_error(exc)
            if isinstance(exc, ValidationError):
                shape, length = response_shape(response), len(response)
            error = str(exc)

    return NodeOutcome(
        status="inconclusive",
        findings=[],
        attempts=MAX_ATTEMPTS,
        latency_ms=round(total_latency),
        error=error,
        reason=reason,
        served_model=_served_model(model),
        response_shape=shape,
        response_len=length,
        tokens=tokens,
    )


def make_model_node(
    name: str, model: Provider | None, diff_path: str | None = None
) -> Callable[[Any], dict]:
    """Build a graph node backed by an optional model provider."""
    if model is None:
        return lambda state: {}

    def node(state: Any) -> dict:
        diff = state.diff
        mcp_tool_calls = []

        # Build prompt for all model calls
        prompt = (
            f"You are the {name} reviewer. Return JSON matching this schema: "
            f"{NodeResponse.model_json_schema()}\n\nDiff:\n{diff.content}"
        )

        # Call the model
        outcome = call_node_model(name, prompt, model)
        findings = [Finding(**finding.model_dump()) for finding in outcome.findings]

        # For reviewer node, fetch evidence through MCP for each finding. The call
        # records what the node asked for, so it uses the reported line (before G7).
        if name == "reviewer" and diff_path:
            for finding in outcome.findings:
                try:
                    mcp_result = read_diff_hunk_mcp(diff_path, finding.file, finding.line)
                    result_status = "found" if mcp_result else "not_found"
                except McpCallError:
                    result_status = "error"
                mcp_tool_calls.append(
                    {
                        "tool": "read_diff_hunk",
                        **file_for_telemetry(finding.file, diff),
                        "line": finding.line,
                        "result": result_status,
                    }
                )

        # The state keeps the re-anchored line; G7 details go as plain dicts, so no
        # new type enters the checkpoint (ADR-011).
        grounding = ground(findings, diff)
        decisions = {**state.decisions, name: outcome.status}
        metrics = {
            **state.metrics,
            name: {
                "attempts": outcome.attempts,
                "latency_ms": outcome.latency_ms,
                "tokens": outcome.tokens,
                "reason": outcome.reason,
                "served_model": outcome.served_model,
                "response_shape": outcome.response_shape,
                "response_len": outcome.response_len,
                "kept": len(grounding.kept),
                "dropped": len(grounding.dropped),
                "reanchored": grounding.reanchored,
                "dropped_findings": grounding.dropped,
                "mcp_tool_calls": mcp_tool_calls,
            },
        }
        return {
            "findings": state.findings + grounding.kept,
            "decisions": decisions,
            "metrics": metrics,
        }

    return node
