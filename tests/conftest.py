"""Shared fixtures: the suite never writes to the user's $HOME (docs/desenho/I4.md, item 0)."""

from __future__ import annotations

import mcp.client.stdio  # noqa: F401
import pytest

# ``stdio_client`` binds ``errlog=sys.stderr`` when the module is first imported. Importing
# it here, under pytest's session-wide capture, keeps that default a real, open file; a
# first import inside a test with capsys/capfd would bind a stream that is gone (or has no
# fileno) for the tests that come after it.


@pytest.fixture(autouse=True)
def _isolated_hitl_dirs(tmp_path_factory: pytest.TempPathFactory, monkeypatch: pytest.MonkeyPatch):
    """Point HITL_REPORTS_DIR and HITL_CHECKPOINT_DIR to a per-test temporary dir.

    The dirs live outside the test's own ``tmp_path``, so tests that list ``tmp_path``
    see only what they created. Subprocesses inherit the environment.
    """
    base = tmp_path_factory.mktemp("hitl-home")
    monkeypatch.setenv("HITL_REPORTS_DIR", str(base / "reports"))
    monkeypatch.setenv("HITL_CHECKPOINT_DIR", str(base / "checkpoints"))
