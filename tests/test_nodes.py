"""Tests for model-node validation and retry behavior."""

import json
from pathlib import Path
from typing import Any, cast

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


# ---------------------------------------------------------------- I3

VULNERABLE_DIFF = Path(__file__).resolve().parent.parent / "examples" / "vulnerable.diff"
SECRET_EVIDENCE = 'secret_key = "sk-12345-hardcoded-secret"'


def _finding(line: int, evidence: str, severity: str = "critical") -> dict:
    return {
        "file": "src/auth.py",
        "line": line,
        "severity": severity,
        "claim": "a claim that must not leak",
        "evidence": evidence,
    }


def test_D_I3_14_mcp_tool_calls_are_per_node():
    """D-I3-14: only the reviewer's metrics carry the MCP call; the others get []."""
    from review_graph.graph import ReviewState, create_review_graph

    def provider(node, prompt):
        if node == "reviewer":
            return json.dumps({"findings": [_finding(13, SECRET_EVIDENCE)]})
        return json.dumps({"findings": []})

    graph = create_review_graph(model=provider, diff_path=str(VULNERABLE_DIFF))
    result = cast(Any, graph).invoke(
        ReviewState(diff=Diff(VULNERABLE_DIFF.read_text()), thread_id="d-i3-14"),
        config={"configurable": {"thread_id": "d-i3-14"}},
    )

    metrics = result["metrics"]
    assert len(metrics["reviewer"]["mcp_tool_calls"]) == 1
    assert metrics["reviewer"]["mcp_tool_calls"][0]["line"] == 13  # the reported line
    assert metrics["security"]["mcp_tool_calls"] == []
    assert metrics["adversarial"]["mcp_tool_calls"] == []
    assert result.get("mcp_tool_calls", []) == []


def test_D_I3_15_node_metrics_carry_reanchored_and_dropped():
    """D-I3-15: one re-anchored and one dropped finding, summarized without text."""
    from review_graph.graph import ReviewState

    state = ReviewState(diff=Diff(VULNERABLE_DIFF.read_text()), thread_id="d-i3-15")

    def model(node, prompt):
        return json.dumps(
            {
                "findings": [
                    _finding(13, SECRET_EVIDENCE),
                    _finding(20, "this exact string does not exist in the diff", "high"),
                ]
            }
        )

    result = make_model_node("security", model)(state)

    metrics = result["metrics"]["security"]
    assert metrics["kept"] == 1
    assert metrics["dropped"] == 1
    assert metrics["reanchored"] == [{"file": "src/auth.py", "line_reported": 13, "line": 14}]
    assert len(metrics["dropped_findings"]) == 1
    dropped = metrics["dropped_findings"][0]
    assert dropped["reason"] == "evidence_not_in_diff"
    assert "evidence" not in dropped and "claim" not in dropped
    assert metrics["mcp_tool_calls"] == []
    # The state keeps the corrected line (risk "O relatório re-checa o grounding").
    assert [f.line for f in result["findings"]] == [14]


class _TokenProvider:
    """Provider that reports tokens: 100 on an invalid answer, then 50 on a valid one."""

    def __init__(self, first: str = "invalid") -> None:
        self.calls = 0
        self.first = first
        self.last_total_tokens: object = None

    def __call__(self, node: str, prompt: str) -> str:
        self.calls += 1
        if self.calls == 1:
            self.last_total_tokens = 100
            if self.first == "raise":
                raise RuntimeError("provider down")
            return "not json"
        self.last_total_tokens = 50
        return json.dumps({"findings": []})


@pytest.mark.parametrize("first", ["invalid", "raise"])
def test_D_I3_16_tokens_summed_over_attempts(first):
    """D-I3-16: 100 (failed attempt) + 50 (valid) = 150."""
    outcome = call_node_model("reviewer", "prompt", _TokenProvider(first))

    assert outcome.status == "ok"
    assert outcome.tokens == 150


def test_D_I3_16_tokens_none_without_attribute_or_with_bool():
    """D-I3-16: no attribute -> None; ``last_total_tokens = True`` -> None."""
    plain = call_node_model("reviewer", "prompt", lambda node, prompt: '{"findings": []}')
    assert plain.tokens is None

    class BoolProvider:
        last_total_tokens = True

        def __call__(self, node: str, prompt: str) -> str:
            return '{"findings": []}'

    assert call_node_model("reviewer", "prompt", BoolProvider()).tokens is None


def test_D_I4_19_mcp_tool_call_of_file_outside_the_diff_has_no_name():
    """D-I4-19: the reviewer records the MCP call with file None and file_len (I4.4)."""
    from review_graph.graph import ReviewState

    diff_path = Path(__file__).parent.parent / "examples" / "vulnerable.diff"
    finding = {**VALID_FINDING, "file": "AKIA-not-a-file", "evidence": "return user"}

    def provider(node: str, prompt: str) -> str:
        findings = [finding] if node == "reviewer" else []
        return json.dumps({"findings": findings})

    node = make_model_node("reviewer", provider, str(diff_path))
    state = ReviewState(diff=Diff(diff_path.read_text()), thread_id="t")

    calls = node(state)["metrics"]["reviewer"]["mcp_tool_calls"]

    assert len(calls) == 1
    assert calls[0]["file"] is None and calls[0]["file_len"] == len("AKIA-not-a-file")
    assert "AKIA" not in json.dumps(calls)


# ---------------------------------------------------------------- I7.1


def test_D_I7_1_1_classify_error_closed_categories() -> None:
    from pydantic import ValidationError

    from review_graph.model import ProviderError
    from review_graph.nodes.common import NodeResponse, classify_error

    def validation(text: str) -> ValidationError:
        try:
            NodeResponse.model_validate_json(text)
        except ValidationError as exc:
            return exc
        raise AssertionError("expected ValidationError")

    cases = [
        (validation("not json"), "invalid_json"),
        (validation('{"findings": 1}'), "schema_mismatch"),
        (ProviderError("HTTP 500"), "http_500"),
        (ProviderError("HTTP 429"), "http_429"),
        (ProviderError("network error"), "network_error"),
        (ProviderError("redirect refused"), "redirect_refused"),
        (ProviderError("invalid response format: x"), "bad_response"),
        (ProviderError("null content in response"), "bad_response"),
        (ProviderError("unexpected error: TimeoutError"), "timeout"),
        (RuntimeError("boom"), "unexpected_error"),
    ]
    for exc, expected in cases:
        assert classify_error(exc) == expected, str(exc)


def test_D_I7_1_2_reason_is_from_last_attempt_and_none_on_success() -> None:
    from review_graph.model import ProviderError
    from review_graph.nodes.common import call_node_model

    errors = iter([ProviderError("HTTP 500"), ProviderError("network error")])

    def failing(node: str, prompt: str) -> str:
        raise next(errors)

    assert call_node_model("reviewer", "p", failing).reason == "network_error"
    assert call_node_model("reviewer", "p", lambda n, p: '{"findings": []}').reason is None


def test_D_I7_1_3_served_model_sanitized_and_optional() -> None:
    from review_graph.nodes.common import call_node_model

    class Serving:
        def __init__(self, response: str, served: str) -> None:
            self.response, self.last_model = response, served

        def __call__(self, node: str, prompt: str) -> str:
            return self.response

    assert (
        call_node_model("reviewer", "p", Serving('{"findings": []}', "m-1")).served_model == "m-1"
    )
    assert call_node_model("reviewer", "p", Serving("not json", "m-2")).served_model == "m-2"
    dirty = Serving('{"findings": []}', "a\nb\u0085\u2028\u202e" + "x" * 300)
    assert call_node_model("reviewer", "p", dirty).served_model == ("ab" + "x" * 300)[:200]
    assert call_node_model("reviewer", "p", lambda n, p: '{"findings": []}').served_model is None


def test_D_I7_1_4_metrics_carry_keys_without_error_text() -> None:
    from review_graph.graph import ReviewState
    from review_graph.nodes.common import make_model_node
    from review_graph.state import Diff

    node = make_model_node("security", lambda n, p: "MARKER-9f3 not json")
    update = node(ReviewState(diff=Diff(content=""), thread_id="t"))
    assert update["metrics"]["security"]["reason"] == "invalid_json"
    assert update["metrics"]["security"]["served_model"] is None
    assert "MARKER-9f3" not in repr(update)


@pytest.mark.parametrize(
    "body, reason",
    [
        ('{"choices": null}', "bad_response"),
        ('{"choices": [{"message": null}]}', "bad_response"),
        ("[]", "bad_response"),
        ('{"choices": [{"message": {"content": ["x"]}}]}', "bad_response"),
        ('{"choices": [{"message": {"content": "{\\"findings\\": []}"}}]}', None),
    ],
)
def test_D_I7_1_7_openai_provider_reason_and_served_model(body: str, reason: str | None) -> None:
    import io

    from review_graph.model import OpenAIProvider
    from review_graph.nodes.common import call_node_model

    class Response(io.BytesIO):
        status = 200

    class Opener:
        def open(self, req: object, timeout: float) -> Response:
            return Response(
                ('{"model": "served-1", ' + body[1:] if body != "[]" else body).encode()
            )

    provider = OpenAIProvider("http://localhost", "k", "auto", "openai://localhost")
    provider._opener = Opener()  # type: ignore[assignment]
    outcome = call_node_model("reviewer", "p", provider)
    assert outcome.reason == reason
    assert outcome.served_model == (None if body == "[]" else "served-1")


class _Opener:
    """Replaces the urllib opener: each call pops a response body or raises."""

    def __init__(self, *steps: object) -> None:
        self.steps = list(steps)

    def open(self, req: object, timeout: float) -> object:
        import io

        step = self.steps.pop(0)
        if isinstance(step, BaseException):
            raise step
        response = io.BytesIO(str(step).encode())
        response.status = 200  # type: ignore[attr-defined]
        return response


def _provider(*steps: object):
    from review_graph.model import OpenAIProvider

    provider = OpenAIProvider("http://localhost", "k", "auto", "openai://localhost")
    provider._opener = _Opener(*steps)  # type: ignore[assignment]
    return provider


def test_D_I7_1_8_reason_from_the_real_provider_errors() -> None:
    import io
    import urllib.error
    from email.message import Message

    from review_graph.nodes.common import call_node_model, classify_error

    def http(code: int) -> urllib.error.HTTPError:
        return urllib.error.HTTPError("u", code, "m", Message(), io.BytesIO(b""))

    cases = [
        (http(429), "http_429"),
        (urllib.error.URLError(OSError("refused")), "network_error"),
        (urllib.error.URLError(TimeoutError()), "timeout"),
        (TimeoutError(), "timeout"),
        (RuntimeError(), "unexpected_error"),
    ]
    for error, expected in cases:
        outcome = call_node_model("reviewer", "p", _provider(error, error))
        assert outcome.reason == expected, repr(error)

    from review_graph.model import ProviderError

    assert classify_error(ProviderError("HTTP abc")) == "http_error"


def test_D_I7_1_9_served_model_does_not_survive_a_failed_call() -> None:
    import io
    import urllib.error
    from email.message import Message

    from review_graph.nodes.common import call_node_model

    error = urllib.error.HTTPError("u", 500, "m", Message(), io.BytesIO(b""))
    provider = _provider('{"model": "served-1", "choices": null}', error)
    outcome = call_node_model("reviewer", "p", provider)
    assert (outcome.reason, outcome.served_model) == ("http_500", None)


def test_D_I7_1_10_shape_and_length_of_unusable_response() -> None:
    from review_graph.nodes.common import call_node_model

    cases = [
        ("  ", "empty"),
        ("```json\n{}\n```", "fenced"),
        ('{"findings": [', "truncated"),
        ('{"findings": 1}', "json_like"),
        ("I found nothing.", "prose"),
    ]
    for text, shape in cases:
        outcome = call_node_model("reviewer", "p", lambda n, p, t=text: t)
        assert (outcome.response_shape, outcome.response_len) == (shape, len(text))
    ok = call_node_model("reviewer", "p", lambda n, p: '{"findings": []}')
    assert (ok.response_shape, ok.response_len) == (None, None)


# ---------------------------------------------------------------- I7.1 Second PR: strip_fence


def test_D_I7_1_12_strip_fence_valid_fenced_response() -> None:
    from review_graph.nodes.common import strip_fence

    # Valid fenced JSON with "json" language
    response = '\x60\x60\x60json\n{\n  "findings": [\n    {\n      "file": "src/app.py",\n      "line": 1,\n      "severity": "high",\n      "claim": "Unsafe code",\n      "evidence": "changed code"\n    }\n  ]\n}\x60\x60\x60'
    expected = '{\n  "findings": [\n    {\n      "file": "src/app.py",\n      "line": 1,\n      "severity": "high",\n      "claim": "Unsafe code",\n      "evidence": "changed code"\n    }\n  ]\n}'
    result = strip_fence(response)
    assert result == expected

    # Fenced without language
    response_no_lang = '\x60\x60\x60\n{\n  "findings": []\n}\x60\x60\x60'
    result_no_lang = strip_fence(response_no_lang)
    assert result_no_lang == '{\n  "findings": []\n}'

    # Uppercase JSON
    response_upper = '\x60\x60\x60JSON\n{"findings": []}\x60\x60\x60'
    result_upper = strip_fence(response_upper)
    assert result_upper == '{"findings": []}'

    # CRLF line endings
    response_crlf = '\x60\x60\x60json\r\n{"findings": []}\r\n\x60\x60\x60'
    result_crlf = strip_fence(response_crlf)
    assert result_crlf == '{"findings": []}'

    # Whitespace around fence
    response_space = '  \x60\x60\x60json\n{"findings": []}\n\x60\x60\x60  '
    result_space = strip_fence(response_space)
    assert result_space == '{"findings": []}'

    # No fence returns same
    response_plain = '{"findings": []}'
    result_plain = strip_fence(response_plain)
    assert result_plain == response_plain


def test_D_I7_1_13_strip_fence_invalid_fenced_response() -> None:
    from review_graph.nodes.common import call_node_model, strip_fence

    # Text before fence
    response_before = 'some text\x60\x60\x60json\n{"findings": []}\n\x60\x60\x60'
    result_before = strip_fence(response_before)
    assert result_before == response_before

    # Text after fence
    response_after = '\x60\x60\x60json\n{"findings": []}\n\x60\x60\x60\nmore text'
    result_after = strip_fence(response_after)
    assert result_after == response_after

    # Unclosed fence
    response_unclosed = '\x60\x60\x60json\n{"findings": []}\n'
    result_unclosed = strip_fence(response_unclosed)
    assert result_unclosed == response_unclosed

    # Python fence (not JSON)
    response_python = "\x60\x60\x60python\nprint('hello')\n\x60\x60\x60"
    result_python = strip_fence(response_python)
    assert result_python == response_python

    # Two fences in sequence
    response_two = '\x60\x60\x60json\n{"findings": []}\n\x60\x60\x60\n\x60\x60\x60json\n{"findings": []}\n\x60\x60\x60'
    # Two fences: the outer match leaves an inner text that is not JSON

    # Verify node becomes inconclusive with invalid_json for these cases
    for response in [
        response_before,
        response_after,
        response_unclosed,
        response_python,
        response_two,
    ]:
        outcome = call_node_model("reviewer", "p", lambda n, p, r=response: r)
        assert outcome.status == "inconclusive"
        assert outcome.reason == "invalid_json"


def test_D_I7_1_14_strip_fence_backticks_inside_json_string() -> None:
    from review_graph.nodes.common import strip_fence

    # Backticks inside a JSON string value (evidence)
    response = '\x60\x60\x60json\n{\n  "findings": [\n    {\n      "file": "src/app.py",\n      "line": 1,\n      "severity": "high",\n      "claim": "Code has backticks",\n      "evidence": "console.log(\x60hello world\x60);"\n    }\n  ]\n}\x60\x60\x60'
    expected = '{\n  "findings": [\n    {\n      "file": "src/app.py",\n      "line": 1,\n      "severity": "high",\n      "claim": "Code has backticks",\n      "evidence": "console.log(\x60hello world\x60);"\n    }\n  ]\n}'
    result = strip_fence(response)
    assert result == expected


def test_D_I7_1_11_broken_error_body_and_dropped_connection() -> None:
    import http.client
    import urllib.error
    from email.message import Message

    from review_graph.nodes.common import call_node_model

    class Broken:
        def read(self, *args: object) -> bytes:
            raise ConnectionResetError

        def close(self) -> None:
            pass

    cases = [
        (urllib.error.HTTPError("u", 504, "m", Message(), Broken()), "http_504"),  # type: ignore[arg-type]
        (http.client.RemoteDisconnected("closed"), "network_error"),
        (http.client.IncompleteRead(b""), "network_error"),
    ]
    for error, expected in cases:
        outcome = call_node_model("reviewer", "p", _provider(error, error))
        assert outcome.reason == expected, repr(error)
