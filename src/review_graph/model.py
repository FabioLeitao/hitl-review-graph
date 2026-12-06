"""Injectable model providers."""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path

type Provider = Callable[[str, str], str]


class FakeProvider:
    """Return deterministic responses loaded from a fixture."""

    def __init__(self, responses: dict[str, object]) -> None:
        configured = responses.get("responses", {})
        self.responses = configured if isinstance(configured, dict) else {}
        self.calls: dict[str, int] = {}

    def __call__(self, node: str, prompt: str) -> str:
        del prompt
        response = self.responses.get(node, {})
        if isinstance(response, list):
            index = min(self.calls.get(node, 0), len(response) - 1)
            response = response[index] if response else {}
            self.calls[node] = self.calls.get(node, 0) + 1
        return response if isinstance(response, str) else json.dumps(response)


def load_provider(spec: str) -> Provider:
    """Load a provider from a model specification."""
    if not spec.startswith("fake://"):
        raise ValueError(f"unsupported model: {spec}")

    path = Path(spec.removeprefix("fake://"))
    try:
        data = json.loads(path.read_text())
        if not isinstance(data, dict) or "responses" not in data:
            raise ValueError
    except (OSError, json.JSONDecodeError, ValueError):
        raise ValueError(f"invalid fake model fixture: {path}") from None
    return FakeProvider(data)
