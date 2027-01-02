"""Injectable model providers."""

from __future__ import annotations

import contextlib
import http.client
import json
import os
import urllib.error
import urllib.request
from collections.abc import Callable
from pathlib import Path
from typing import Protocol, runtime_checkable
from urllib.parse import urlparse

type Provider = Callable[[str, str], str]


@runtime_checkable
class ReportsTokens(Protocol):
    """A provider that exposes the total tokens of its last call."""

    last_total_tokens: int | None


class ProviderError(Exception):
    """Error raised by a provider when the call fails."""

    pass


class NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Redirect handler that refuses all redirects."""

    def http_error_302(self, req, fp, code, msg, headers):
        raise ProviderError("redirect refused")

    def http_error_301(self, req, fp, code, msg, headers):
        raise ProviderError("redirect refused")

    def http_error_303(self, req, fp, code, msg, headers):
        raise ProviderError("redirect refused")

    def http_error_307(self, req, fp, code, msg, headers):
        raise ProviderError("redirect refused")

    def http_error_308(self, req, fp, code, msg, headers):
        raise ProviderError("redirect refused")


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

    def __init__(
        self, base_url: str, api_key: str, model: str, spec: str, timeout: float = 60.0
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model
        self.spec = spec
        self.timeout = timeout
        self.last_total_tokens: int | None = None
        self.last_model: str | None = None  # the model the gateway says it served
        # Build opener that refuses redirects
        self._opener = urllib.request.build_opener(NoRedirectHandler)

    def __call__(self, node: str, prompt: str) -> str:
        del node
        self.last_total_tokens = None
        self.last_model = None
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
            with self._opener.open(req, timeout=self.timeout) as resp:
                if resp.status >= 400:
                    resp.read()  # consume body to avoid resource warning
                    raise ProviderError(f"HTTP {resp.status}")
                body = resp.read().decode("utf-8")
        except urllib.error.HTTPError as e:
            with contextlib.suppress(Exception):  # a broken body must not hide the status
                e.read()  # consume body to avoid resource warning
            raise ProviderError(f"HTTP {e.code}") from None
        except urllib.error.URLError as e:
            if isinstance(e.reason, TimeoutError):  # connect or send timeout
                raise ProviderError("unexpected error: TimeoutError") from None
            raise ProviderError("network error") from None
        except (ConnectionError, http.client.HTTPException):
            raise ProviderError("network error") from None
        except ProviderError:
            raise  # Re-raise ProviderError (e.g., redirect refused) without wrapping
        except Exception as e:
            raise ProviderError(f"unexpected error: {type(e).__name__}") from None

        try:
            data = json.loads(body)
        except json.JSONDecodeError as e:
            raise ProviderError(f"invalid response format: {e}") from None
        # Tokens are recorded even when the content turns out to be invalid.
        self.last_total_tokens = _total_tokens(data)
        served = data.get("model") if isinstance(data, dict) else None
        self.last_model = served if isinstance(served, str) else None
        try:
            content = data["choices"][0]["message"]["content"]
            if content is None:
                raise ProviderError("null content in response")
            if not isinstance(content, str):
                raise ProviderError("invalid response format: content is not a string")
            return content
        except (KeyError, IndexError, TypeError) as e:
            raise ProviderError(f"invalid response format: {e}") from None


def _total_tokens(data: object) -> int | None:
    """``usage.total_tokens`` when it is a non-negative int (bool excluded), else None."""
    usage = data.get("usage") if isinstance(data, dict) else None
    total = usage.get("total_tokens") if isinstance(usage, dict) else None
    if isinstance(total, bool) or not isinstance(total, int) or total < 0:
        return None
    return total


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

        # Validate base_url: reject http:// unless host is localhost or 127.0.0.1
        parsed = urlparse(base_url)
        if parsed.scheme == "http":
            host = parsed.hostname or ""
            if host not in ("127.0.0.1", "localhost"):
                raise ValueError(
                    f"REVIEW_BASE_URL uses insecure http://; only 127.0.0.1 or localhost allowed (got {host})"
                )

        api_key = os.environ.get("REVIEW_API_KEY")
        if not api_key:
            raise ValueError("REVIEW_API_KEY is not set")
        model = os.environ.get("REVIEW_MODEL")
        if not model:
            raise ValueError("REVIEW_MODEL is not set")
        # Optional timeout for OpenAI-compatible provider, default 60s
        timeout = float(os.environ.get("REVIEW_API_TIMEOUT", "60.0"))
        return OpenAIProvider(base_url, api_key, model, spec, timeout=timeout)

    raise ValueError(f"unsupported model: {spec}")
