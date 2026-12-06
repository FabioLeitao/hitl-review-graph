"""Tests for injectable model providers."""

import json
from pathlib import Path

import pytest

from review_graph.model import FakeProvider, load_provider


class TestFakeProvider:
    def test_D4_B1_1_repeats_single_response(self):
        provider = FakeProvider({"responses": {"reviewer": {"decision": "continue"}}})

        first = provider("reviewer", "prompt")
        second = provider("reviewer", "prompt")

        assert first == second == json.dumps({"decision": "continue"})

    def test_D4_B1_2_consumes_response_list_and_preserves_strings(self):
        provider = FakeProvider({"responses": {"reviewer": [{"attempt": 1}, "raw"]}})

        assert provider("reviewer", "prompt") == json.dumps({"attempt": 1})
        assert provider("reviewer", "prompt") == "raw"
        assert provider("reviewer", "prompt") == "raw"

    def test_D4_B1_3_returns_empty_json_for_missing_node(self):
        provider = FakeProvider({"responses": {}})

        assert provider("reviewer", "prompt") == "{}"

    @pytest.mark.parametrize("fixture", ["missing.json", "invalid.json", "empty.json"])
    def test_D4_B1_4_rejects_invalid_fixture(self, tmp_path: Path, fixture: str):
        path = tmp_path / fixture
        if fixture == "invalid.json":
            path.write_text("{")
        elif fixture == "empty.json":
            path.write_text("{}")

        with pytest.raises(ValueError, match=str(path)):
            load_provider(f"fake://{path}")

    def test_D4_B1_5_rejects_unsupported_model(self):
        with pytest.raises(ValueError, match="unsupported model"):
            load_provider("ollama://x")
