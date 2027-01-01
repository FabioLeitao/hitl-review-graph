"""Tests for the OpenAI-compatible provider (C4)."""

from __future__ import annotations

import http.server
import json
import os
import socket
import threading
from contextlib import closing
from pathlib import Path
from unittest import mock

import pytest

from review_graph.model import OpenAIProvider, ProviderError, load_provider


@pytest.fixture(autouse=True)
def _restore_environ():
    """The tests below write to ``os.environ``; nothing leaks to the next one."""
    with mock.patch.dict(os.environ):
        yield


def find_free_port() -> int:
    """Find a free port on localhost."""
    with closing(socket.socket(socket.AF_INET, socket.SOCK_STREAM)) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class FakeOpenAIHandler(http.server.BaseHTTPRequestHandler):
    """Handler that mimics OpenAI chat completions API."""

    def __init__(self, *args, response_data: dict | None = None, status_code: int = 200, **kwargs):
        self.response_data = response_data or {"choices": [{"message": {"content": ""}}]}
        self.status_code = status_code
        super().__init__(*args, **kwargs)

    def do_POST(self):
        if self.path != "/chat/completions":
            self.send_response(404)
            self.end_headers()
            return

        content_length = int(self.headers.get("Content-Length", 0))
        self.rfile.read(content_length).decode("utf-8")
        # We don't need to validate the request for these tests

        self.send_response(self.status_code)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps(self.response_data).encode("utf-8"))

    def log_message(self, format, *args):
        # Suppress logging
        pass


class TestOpenAIProvider:
    """Tests for the OpenAI-compatible provider."""

    def _make_server(self, port: int, response_data: dict | None = None, status_code: int = 200):
        """Create a test server with custom response."""

        def handler(*args, **kwargs):
            return FakeOpenAIHandler(
                *args, response_data=response_data, status_code=status_code, **kwargs
            )

        server = http.server.HTTPServer(("127.0.0.1", port), handler)
        return server

    def test_happy_path(self, tmp_path: Path):
        """Happy path: provider returns valid JSON response."""
        port = find_free_port()
        content = json.dumps(
            {
                "findings": [
                    {
                        "file": "test.py",
                        "line": 1,
                        "severity": "high",
                        "claim": "test",
                        "evidence": "code",
                    }
                ]
            }
        )
        response_data = {"choices": [{"message": {"content": content}}]}
        server = self._make_server(port, response_data)

        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()

        try:
            os.environ["REVIEW_BASE_URL"] = f"http://127.0.0.1:{port}"
            os.environ["REVIEW_API_KEY"] = "test-key"
            os.environ["REVIEW_MODEL"] = "gpt-4o-mini"

            provider = load_provider("openai://freellmapi")
            result = provider("reviewer", "test prompt")

            assert '"findings"' in result
            assert "test" in result
        finally:
            server.shutdown()
            server.server_close()
            for k in ["REVIEW_BASE_URL", "REVIEW_API_KEY", "REVIEW_MODEL"]:
                os.environ.pop(k, None)

    def test_http_500_raises_provider_error(self, tmp_path: Path):
        """HTTP 500 from server raises ProviderError."""
        port = find_free_port()
        server = self._make_server(port, status_code=500)

        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()

        try:
            os.environ["REVIEW_BASE_URL"] = f"http://127.0.0.1:{port}"
            os.environ["REVIEW_API_KEY"] = "test-key"
            os.environ["REVIEW_MODEL"] = "gpt-4o-mini"

            provider = load_provider("openai://freellmapi")

            with pytest.raises(ProviderError) as exc_info:
                provider("reviewer", "test prompt")

            error_msg = str(exc_info.value)
            assert "test-key" not in error_msg
            assert "500" in error_msg
        finally:
            server.shutdown()
            server.server_close()
            for k in ["REVIEW_BASE_URL", "REVIEW_API_KEY", "REVIEW_MODEL"]:
                os.environ.pop(k, None)

    def test_missing_base_url_raises_value_error(self):
        """Missing REVIEW_BASE_URL raises ValueError with variable name."""
        os.environ.pop("REVIEW_BASE_URL", None)
        os.environ["REVIEW_API_KEY"] = "test-key"
        os.environ["REVIEW_MODEL"] = "gpt-4o-mini"

        with pytest.raises(ValueError) as exc_info:
            load_provider("openai://freellmapi")

        error_msg = str(exc_info.value)
        assert "REVIEW_BASE_URL" in error_msg
        assert "test-key" not in error_msg

    def test_missing_api_key_raises_value_error(self):
        """Missing REVIEW_API_KEY raises ValueError with variable name."""
        os.environ["REVIEW_BASE_URL"] = "http://127.0.0.1:9999"
        os.environ.pop("REVIEW_API_KEY", None)
        os.environ["REVIEW_MODEL"] = "gpt-4o-mini"

        with pytest.raises(ValueError) as exc_info:
            load_provider("openai://freellmapi")

        error_msg = str(exc_info.value)
        assert "REVIEW_API_KEY" in error_msg

    def test_missing_model_raises_value_error(self):
        """Missing REVIEW_MODEL raises ValueError with variable name."""
        os.environ["REVIEW_BASE_URL"] = "http://127.0.0.1:9999"
        os.environ["REVIEW_API_KEY"] = "test-key"
        os.environ.pop("REVIEW_MODEL", None)

        with pytest.raises(ValueError) as exc_info:
            load_provider("openai://freellmapi")

        error_msg = str(exc_info.value)
        assert "REVIEW_MODEL" in error_msg

    def test_unknown_scheme_raises_value_error(self):
        """Unknown scheme still raises ValueError."""
        with pytest.raises(ValueError) as exc_info:
            load_provider("unknown://model")

        assert "unsupported model" in str(exc_info.value)

    def test_http_non_localhost_raises_value_error(self):
        """http:// base URL with non-localhost host should raise ValueError."""
        os.environ["REVIEW_BASE_URL"] = "http://example.com/v1"
        os.environ["REVIEW_API_KEY"] = "test-key"
        os.environ["REVIEW_MODEL"] = "gpt-4o-mini"

        with pytest.raises(ValueError) as exc_info:
            load_provider("openai://model")

        assert "insecure http://" in str(exc_info.value)
        assert "example.com" in str(exc_info.value)

        # Cleanup
        for k in ["REVIEW_BASE_URL", "REVIEW_API_KEY", "REVIEW_MODEL"]:
            os.environ.pop(k, None)

    def test_http_localhost_allowed(self, tmp_path: Path):
        """http:// with localhost should be allowed."""
        os.environ["REVIEW_BASE_URL"] = "http://localhost:8080/v1"
        os.environ["REVIEW_API_KEY"] = "test-key"
        os.environ["REVIEW_MODEL"] = "gpt-4o-mini"

        # Should not raise ValueError for localhost
        # Will fail later with network error since no server, but not ValueError
        provider = load_provider("openai://model")
        assert provider is not None

        # Cleanup
        for k in ["REVIEW_BASE_URL", "REVIEW_API_KEY", "REVIEW_MODEL"]:
            os.environ.pop(k, None)

    def test_http_127_0_0_1_allowed(self, tmp_path: Path):
        """http:// with 127.0.0.1 should be allowed."""
        os.environ["REVIEW_BASE_URL"] = "http://127.0.0.1:8080/v1"
        os.environ["REVIEW_API_KEY"] = "test-key"
        os.environ["REVIEW_MODEL"] = "gpt-4o-mini"

        provider = load_provider("openai://model")
        assert provider is not None

        # Cleanup
        for k in ["REVIEW_BASE_URL", "REVIEW_API_KEY", "REVIEW_MODEL"]:
            os.environ.pop(k, None)

    def test_redirect_302_raises_provider_error(self, tmp_path: Path):
        """Server responding with 302 redirect should raise ProviderError."""
        port = find_free_port()

        class RedirectHandler(http.server.BaseHTTPRequestHandler):
            def do_POST(self):
                self.send_response(302)
                self.send_header("Location", "http://evil.com")
                self.end_headers()

            def log_message(self, format, *args):
                pass

        server = http.server.HTTPServer(("127.0.0.1", port), RedirectHandler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()

        try:
            os.environ["REVIEW_BASE_URL"] = f"http://127.0.0.1:{port}"
            os.environ["REVIEW_API_KEY"] = "test-key"
            os.environ["REVIEW_MODEL"] = "gpt-4o-mini"

            provider = load_provider("openai://model")

            with pytest.raises(ProviderError) as exc_info:
                provider("reviewer", "test prompt")

            assert "redirect refused" in str(exc_info.value)
        finally:
            server.shutdown()
            server.server_close()
            for k in ["REVIEW_BASE_URL", "REVIEW_API_KEY", "REVIEW_MODEL"]:
                os.environ.pop(k, None)

    def test_null_content_raises_provider_error(self, tmp_path: Path):
        """Null content in response should raise ProviderError."""
        port = find_free_port()

        null_response = {"choices": [{"message": {"content": None}}]}

        class NullContentHandler(http.server.BaseHTTPRequestHandler):
            def do_POST(self):
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps(null_response).encode("utf-8"))

            def log_message(self, format, *args):
                pass

        server = http.server.HTTPServer(("127.0.0.1", port), NullContentHandler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()

        try:
            os.environ["REVIEW_BASE_URL"] = f"http://127.0.0.1:{port}"
            os.environ["REVIEW_API_KEY"] = "test-key"
            os.environ["REVIEW_MODEL"] = "gpt-4o-mini"

            provider = load_provider("openai://model")

            with pytest.raises(ProviderError) as exc_info:
                provider("reviewer", "test prompt")

            assert "null content" in str(exc_info.value).lower()
        finally:
            server.shutdown()
            server.server_close()
            for k in ["REVIEW_BASE_URL", "REVIEW_API_KEY", "REVIEW_MODEL"]:
                os.environ.pop(k, None)

    def test_monkeypatch_setenv_usage(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
        """Test using monkeypatch.setenv for environment variables."""
        port = find_free_port()

        response_data = {"choices": [{"message": {"content": "test response"}}]}

        class TestHandler(http.server.BaseHTTPRequestHandler):
            def do_POST(self):
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps(response_data).encode("utf-8"))

            def log_message(self, format, *args):
                pass

        server = http.server.HTTPServer(("127.0.0.1", port), TestHandler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()

        try:
            # Use monkeypatch instead of os.environ
            monkeypatch.setenv("REVIEW_BASE_URL", f"http://127.0.0.1:{port}")
            monkeypatch.setenv("REVIEW_API_KEY", "test-key")
            monkeypatch.setenv("REVIEW_MODEL", "gpt-4o-mini")

            provider = load_provider("openai://model")
            result = provider("reviewer", "test prompt")

            assert result == "test response"
        finally:
            server.shutdown()
            server.server_close()
            # monkeypatch automatically cleans up

    def test_http_500_error_message_does_not_leak_response_body(self, tmp_path: Path):
        """HTTP 500 error message must not contain the response body (SECRET-BODY)."""
        port = find_free_port()
        secret_body = "SECRET-BODY"
        response_data = {"error": "internal error", "detail": secret_body}
        server = self._make_server(port, response_data=response_data, status_code=500)

        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()

        try:
            os.environ["REVIEW_BASE_URL"] = f"http://127.0.0.1:{port}"
            os.environ["REVIEW_API_KEY"] = "test-key"
            os.environ["REVIEW_MODEL"] = "gpt-4o-mini"

            provider = load_provider("openai://freellmapi")

            with pytest.raises(ProviderError) as exc_info:
                provider("reviewer", "test prompt")

            error_msg = str(exc_info.value)
            assert "test-key" not in error_msg
            assert "500" in error_msg
            assert secret_body not in error_msg, f"Response body leaked in error: {error_msg}"
        finally:
            server.shutdown()
            server.server_close()
            for k in ["REVIEW_BASE_URL", "REVIEW_API_KEY", "REVIEW_MODEL"]:
                os.environ.pop(k, None)

    def test_empty_api_key_raises_value_error(self):
        """Empty REVIEW_API_KEY ('') raises ValueError like missing key."""
        os.environ["REVIEW_BASE_URL"] = "http://127.0.0.1:9999"
        os.environ["REVIEW_API_KEY"] = ""  # Empty string
        os.environ["REVIEW_MODEL"] = "gpt-4o-mini"

        with pytest.raises(ValueError) as exc_info:
            load_provider("openai://freellmapi")

        error_msg = str(exc_info.value)
        assert "REVIEW_API_KEY" in error_msg

        # Cleanup
        for k in ["REVIEW_BASE_URL", "REVIEW_API_KEY", "REVIEW_MODEL"]:
            os.environ.pop(k, None)

    def test_http_401_raises_provider_error(self, tmp_path: Path):
        """HTTP 401 from server raises ProviderError (counts as attempt, not exit 1)."""
        port = find_free_port()
        server = self._make_server(port, status_code=401)

        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()

        try:
            os.environ["REVIEW_BASE_URL"] = f"http://127.0.0.1:{port}"
            os.environ["REVIEW_API_KEY"] = "test-key"
            os.environ["REVIEW_MODEL"] = "gpt-4o-mini"

            provider = load_provider("openai://freellmapi")

            with pytest.raises(ProviderError) as exc_info:
                provider("reviewer", "test prompt")

            error_msg = str(exc_info.value)
            assert "test-key" not in error_msg
            assert "401" in error_msg
        finally:
            server.shutdown()
            server.server_close()
            for k in ["REVIEW_BASE_URL", "REVIEW_API_KEY", "REVIEW_MODEL"]:
                os.environ.pop(k, None)

    def test_timeout_parameter(self, tmp_path: Path):
        """Timeout is configurable via provider constructor."""
        port = find_free_port()

        # Server that accepts connection but never responds
        class SlowHandler(http.server.BaseHTTPRequestHandler):
            def do_POST(self):
                import time

                time.sleep(10)  # Never responds in time

            def log_message(self, format, *args):
                pass

        server = http.server.HTTPServer(("127.0.0.1", port), SlowHandler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()

        try:
            os.environ["REVIEW_BASE_URL"] = f"http://127.0.0.1:{port}"
            os.environ["REVIEW_API_KEY"] = "test-key"
            os.environ["REVIEW_MODEL"] = "gpt-4o-mini"

            # Create provider with short timeout (0.2 seconds)
            provider = OpenAIProvider(
                base_url=f"http://127.0.0.1:{port}",
                api_key="test-key",
                model="gpt-4o-mini",
                spec="openai://test",
                timeout=0.2,
            )

            import time

            start = time.time()
            with pytest.raises(ProviderError) as exc_info:
                provider("reviewer", "test prompt")
            elapsed = time.time() - start

            # Should timeout in less than 2 seconds (not the default 60)
            assert elapsed < 2.0, f"Timeout took too long: {elapsed}s"
            assert (
                "timeout" in str(exc_info.value).lower()
                or "timed out" in str(exc_info.value).lower()
            )
        finally:
            server.shutdown()
            server.server_close()
            for k in ["REVIEW_BASE_URL", "REVIEW_API_KEY", "REVIEW_MODEL"]:
                os.environ.pop(k, None)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])


# ---------------------------------------------------------------- I3: tokens


class _QueueHandler(http.server.BaseHTTPRequestHandler):
    """Answers each POST with the next queued body (OpenAI chat completion shape)."""

    queue: list[dict] = []

    def do_POST(self):  # noqa: N802 (http.server API)
        self.rfile.read(int(self.headers.get("Content-Length", 0)))
        body = json.dumps(self.queue.pop(0)).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format, *args):  # noqa: A002
        pass


def _completion(content: str, usage: dict | None = None) -> dict:
    data: dict = {"choices": [{"message": {"content": content}}]}
    if usage is not None:
        data["usage"] = usage
    return data


def test_D_I3_17_openai_provider_reports_total_tokens(monkeypatch):
    """D-I3-17: usage.total_tokens -> last_total_tokens; reset to None on each call."""
    monkeypatch.setenv("NO_PROXY", "127.0.0.1,localhost")
    monkeypatch.setenv("no_proxy", "127.0.0.1,localhost")
    valid = json.dumps({"findings": []})

    class Handler(_QueueHandler):
        queue = [
            _completion(valid, {"total_tokens": 42}),
            _completion(valid),
            _completion("not json", {"total_tokens": 7}),
            _completion(valid, {"total_tokens": True}),
        ]

    server = http.server.HTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        port = server.server_address[1]
        provider = OpenAIProvider(f"http://127.0.0.1:{port}", "k", "m", "openai://x")

        provider("reviewer", "p")
        assert provider.last_total_tokens == 42

        provider("reviewer", "p")  # no usage after a call that had it
        assert provider.last_total_tokens is None

        provider("reviewer", "p")  # invalid content still records usage
        assert provider.last_total_tokens == 7

        provider("reviewer", "p")  # bool is not a token count
        assert provider.last_total_tokens is None
    finally:
        server.shutdown()
        server.server_close()
