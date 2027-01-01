"""Path validation of the MCP tool and the configurable timeouts (ADR-045)."""

import os
import subprocess
import sys
from pathlib import Path

import pytest

from review_graph.model import OpenAIProvider, load_provider
from review_graph.nodes import common

DIFF = str(Path(__file__).resolve().parent.parent / "examples" / "vulnerable.diff")


@pytest.mark.parametrize(
    "file",
    ["../x", "/etc/passwd", "\uff0e\uff0e/x", "\u2025/x", "\uff0fetc/passwd"],
    ids=["dotdot", "absolute", "fullwidth-dots", "two-dot-leader", "fullwidth-slash"],
)
def test_mcp_tool_rejects_path(file: str):
    with pytest.raises(common.McpCallError, match="returned an error"):
        common.read_diff_hunk_mcp(DIFF, file, 1)


def test_mcp_tool_zero_width_path_is_not_rejected_but_finds_nothing():
    """NFKC keeps U+200B. The name is only a lookup key, so nothing is returned."""
    assert not common.read_diff_hunk_mcp(DIFF, ".\u200b./x", 1)


def test_mcp_timeout_becomes_mcp_call_error(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(common, "MCP_TIMEOUT", 0)
    with pytest.raises(common.McpCallError, match="timed out"):
        common.read_diff_hunk_mcp(DIFF, "src/auth.py", 14)


@pytest.mark.parametrize(("value", "expected"), [(None, 30.0), ("2.5", 2.5)])
def test_mcp_timeout_env(value: str | None, expected: float):
    """The variable is read at import time, hence the fresh interpreter."""
    env = {k: v for k, v in os.environ.items() if k != "REVIEW_MCP_TIMEOUT"}
    if value is not None:
        env["REVIEW_MCP_TIMEOUT"] = value
    code = "from review_graph.nodes.common import MCP_TIMEOUT; import sys; sys.stdout.write(str(MCP_TIMEOUT))"
    out = subprocess.run(
        [sys.executable, "-c", code], env=env, capture_output=True, text=True, check=True
    )
    assert float(out.stdout) == expected


@pytest.mark.parametrize(("value", "expected"), [(None, 60.0), ("2.5", 2.5)])
def test_api_timeout_env(monkeypatch: pytest.MonkeyPatch, value: str | None, expected: float):
    monkeypatch.setenv("REVIEW_BASE_URL", "http://127.0.0.1:1")
    monkeypatch.setenv("REVIEW_API_KEY", "k")
    monkeypatch.setenv("REVIEW_MODEL", "m")
    monkeypatch.delenv("REVIEW_API_TIMEOUT", raising=False)
    if value is not None:
        monkeypatch.setenv("REVIEW_API_TIMEOUT", value)
    provider = load_provider("openai://x")
    assert isinstance(provider, OpenAIProvider)
    assert provider.timeout == expected
