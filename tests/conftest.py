"""Shared fixtures: the suite never writes to the user's $HOME (docs/desenho/I4.md, item 0)."""

from __future__ import annotations

import pytest


@pytest.fixture(autouse=True)
def _isolated_hitl_dirs(tmp_path_factory: pytest.TempPathFactory, monkeypatch: pytest.MonkeyPatch):
    """Point HITL_REPORTS_DIR and HITL_CHECKPOINT_DIR to a per-test temporary dir.

    The dirs live outside the test's own ``tmp_path``, so tests that list ``tmp_path``
    see only what they created. Subprocesses inherit the environment.
    """
    base = tmp_path_factory.mktemp("hitl-home")
    monkeypatch.setenv("HITL_REPORTS_DIR", str(base / "reports"))
    monkeypatch.setenv("HITL_CHECKPOINT_DIR", str(base / "checkpoints"))
