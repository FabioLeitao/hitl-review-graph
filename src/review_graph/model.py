"""Injectable model providers."""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from collections.abc import Callable
from pathlib import Path

type Provider = Callable[[str, str], str]


class ProviderError(Exception):
    """Error raised by a provider when the call fails."""

    pass


class FakeProvider:
    """Return deterministic responses loaded from a fixture."""

    def __init__(self, responses: dict[str, object], spec: str | None = None) -> None:
        configured = responses.get("responses", {})
        self.responses = configured if isinstance(configured, dict) else {}
        self.calls: dict[str, int] = {}
        self.spec = spec

    def __call__(self, node: str, prompt: str) -> str:
        del prompt
        response = self.responses.get(node, {})
        if isinstance(response, list):
            index = min(self.calls.get(node, 0), len(response) - 1)
            response = response[index] if response else {}
            self.calls[node] = self.calls.get(node, 0) + 1
        return response if isinstance(response, str) else json.dumps(response)


class OpenAIProvider:
    """OpenAI-compatible provider using urllib."""

    def __init__(self, base_url: str, api_key: str, model: str, spec: str) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model
        self.spec = spec

    def __call__(self, node: str, prompt: str) -> str:
        del node
        url = f"{self.base_url}/chat/completions"
        data = {
            "model": self.model,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.0,
        }
        body = json.dumps(data).encode("utf-8")
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.api_key}",
        }

        req = urllib.request.Request(url, data=body, headers=headers, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                if resp.status >= 400:
                    resp.read()  # consume body to avoid resource warning
                    raise ProviderError(f"HTTP {resp.status}")
                body = resp.read().decode("utf-8")
        except urllib.error.HTTPError as e:
            e.read()  # consume body to avoid resource warning
            raise ProviderError(f"HTTP {e.code}") from None
        except urllib.error.URLError:
            raise ProviderError("network error") from None
        except Exception as e:
            raise ProviderError(f"unexpected error: {type(e).__name__}") from None

        try:
            data = json.loads(body)
            return data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, json.JSONDecodeError) as e:
            raise ProviderError(f"invalid response format: {e}") from None


def load_provider(spec: str) -> Provider:
    """Load a provider from a model specification."""
    if spec.startswith("fake://"):
        path = Path(spec.removeprefix("fake://"))
        try:
            data = json.loads(path.read_text())
            if not isinstance(data, dict) or "responses" not in data:
                raise ValueError
        except (OSError, json.JSONDecodeError, ValueError):
            raise ValueError(f"invalid fake model fixture: {path}") from None
        return FakeProvider(data, spec=spec)

    if spec.startswith("openai://"):
        base_url = os.environ.get("REVIEW_BASE_URL")
        if not base_url:
            raise ValueError("REVIEW_BASE_URL is not set")
        api_key = os.environ.get("REVIEW_API_KEY")
        if not api_key:
            raise ValueError("REVIEW_API_KEY is not set")
        model = os.environ.get("REVIEW_MODEL")
        if not model:
            raise ValueError("REVIEW_MODEL is not set")
        return OpenAIProvider(base_url, api_key, model, spec)

    raise ValueError(f"unsupported model: {spec}")
