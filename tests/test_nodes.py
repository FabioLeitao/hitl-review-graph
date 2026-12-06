"""Tests for model-node validation and retry behavior."""

import json

import pytest
from pydantic import ValidationError

from review_graph.nodes.common import NodeResponse, call_node_model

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
    valid = NodeResponse.model_validate(
        {"findings": [], "decision": "x", "extra": 1}
    )

    assert valid.findings == []
    with pytest.raises(ValidationError):
        NodeResponse.model_validate({"invalid_field": 1})
