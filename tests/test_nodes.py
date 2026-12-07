"""Tests for model-node validation and retry behavior."""

import json

import pytest
from pydantic import ValidationError

from review_graph.nodes.common import (
    NodeResponse,
    call_node_model,
    make_model_node,
)
from review_graph.state import Diff

VALID_FINDING = {
    "file": "src/app.py",
    "line": 1,
    "severity": "high",
    "claim": "Unsafe code",
    "evidence": "changed code",
}


def test_D4_B3_1_valid_response_succeeds_first_try():
    calls = []

    def provider(node, prompt):
        calls.append((node, prompt))
        return json.dumps({"findings": [VALID_FINDING]})

    outcome = call_node_model("reviewer", "prompt", provider)

    assert outcome.status == "ok"
    assert outcome.attempts == 1
    assert len(calls) == 1


def test_D4_B3_2_retries_invalid_then_valid_response():
    responses = ["not json", json.dumps({"findings": []})]

    outcome = call_node_model("reviewer", "prompt", lambda node, prompt: responses.pop(0))

    assert outcome.status == "ok"
    assert outcome.attempts == 2


def test_D4_B3_3_stops_after_two_invalid_responses():
    calls = 0

    def provider(node, prompt):
        nonlocal calls
        calls += 1
        return "{}"

    outcome = call_node_model("reviewer", "prompt", provider)

    assert outcome.status == "inconclusive"
    assert outcome.attempts == 2
    assert outcome.findings == []
    assert calls == 2


def test_D4_B3_4_exceptions_and_empty_text_count_as_attempts():
    calls = 0

    def provider(node, prompt):
        nonlocal calls
        calls += 1
        if calls == 1:
            raise RuntimeError("provider down")
        return ""

    outcome = call_node_model("reviewer", "prompt", provider)

    assert outcome.status == "inconclusive"
    assert outcome.attempts == 2
    assert calls == 2


def test_D4_B3_5_latency_uses_injected_clock():
    times = iter([0.0, 0.01, 0.01, 0.03])

    outcome = call_node_model(
        "reviewer",
        "prompt",
        lambda node, prompt: "{}",
        clock=lambda: next(times),
    )

    assert outcome.latency_ms == 30


def test_D4_B3_6_schema_allows_extra_keys_but_requires_findings():
    valid = NodeResponse.model_validate({"findings": [], "decision": "x", "extra": 1})

    assert valid.findings == []
    with pytest.raises(ValidationError):
        NodeResponse.model_validate({"invalid_field": 1})


def test_D4_B3_7_model_node_drops_ungrounded_findings():
    state = type(
        "State",
        (),
        {
            "diff": Diff(
                "diff --git a/src/app.py b/src/app.py\n"
                "+++ b/src/app.py\n@@ -1 +1 @@\n"
                "+safe change\n"
            ),
            "findings": [],
            "decisions": {},
            "metrics": {},
        },
    )()

    def model(node, prompt):
        return json.dumps({"findings": [VALID_FINDING]})

    result = make_model_node("reviewer", model)(state)

    assert result["findings"] == []
    assert result["metrics"]["reviewer"]["kept"] == 0
    assert result["metrics"]["reviewer"]["dropped"] == 1


def test_D4_B3_8_model_node_without_model_returns_empty_update():
    state = type("State", (), {})()

    assert make_model_node("reviewer", None)(state) == {}


def test_mcp_call_error_is_not_wrapped_in_exception_group():
    """Blocker 2: a path-traversal file makes the tool fail; the caller must get McpCallError."""
    import pathlib

    import pytest

    from review_graph.nodes.common import McpCallError, read_diff_hunk_mcp

    diff = pathlib.Path(__file__).resolve().parent.parent / "examples" / "vulnerable.diff"
    with pytest.raises(McpCallError):
        read_diff_hunk_mcp(str(diff), "../x", 1)
