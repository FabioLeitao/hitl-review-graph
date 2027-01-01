"""Path validation, timeouts and the follow-ups closed with them (ADR-026 to ADR-029)."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from review_graph.cli import escape_control_chars, main, redact_model_spec
from review_graph.model import OpenAIProvider, load_provider
from review_graph.nodes import common
from review_graph.state import Diff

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


def test_mcp_deadline_covers_a_server_that_never_answers(monkeypatch: pytest.MonkeyPatch, tmp_path):
    """The handshake hangs, not the tool call (#8, S2)."""
    hang = tmp_path / "hang.sh"
    hang.write_text("#!/bin/sh\nexec sleep 30\n")
    hang.chmod(0o755)
    monkeypatch.setattr(common.sys, "executable", str(hang))
    monkeypatch.setattr(common, "MCP_TIMEOUT", 0.3)
    with pytest.raises(common.McpCallError, match="timed out"):
        common.read_diff_hunk_mcp(DIFF, "src/auth.py", 14)


def test_mcp_server_that_cannot_start_is_mcp_call_error(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(common.sys, "executable", "/nonexistent/python")
    with pytest.raises(common.McpCallError, match="failed"):
        common.read_diff_hunk_mcp(DIFF, "src/auth.py", 14)


HEADER = "diff --git a/a.c b/a.c\n--- a/a.c\n+++ b/a.c\n"


def test_added_line_that_looks_like_a_file_header_is_content():
    diff = Diff(HEADER + "@@ -1 +1,3 @@\n ctx\n+++ counter;\n+danger(x);\n")
    assert diff._file_hunks == {"a.c": [(1, "ctx"), (2, "++ counter;"), (3, "danger(x);")]}


def test_removed_and_added_pair_that_looks_like_a_header_does_not_open_a_file():
    diff = Diff(HEADER + "@@ -1,2 +1,2 @@\n--- a/fake\n+++ b/fake\n ctx\n")
    assert diff._file_hunks == {"a.c": [(1, "++ b/fake"), (2, "ctx")]}


def test_second_hunk_second_file_and_deleted_file():
    diff = Diff(
        HEADER
        + "@@ -1,2 +1,2 @@\n-old\n+new\n \n@@ -9,0 +10 @@\n+ten\n\\ No newline at end of file\n"
        + "diff --git a/gone b/gone\n--- a/gone\n+++ /dev/null\n@@ -1 +0,0 @@\n-x\n"
        + "diff --git a/b.c b/b.c\n--- a/b.c\n+++ b/b.c\n@@ -0,0 +1 @@\n+b\n"
    )
    assert diff._file_hunks == {"a.c": [(1, "new"), (2, ""), (10, "ten")], "b.c": [(1, "b")]}


def _fixture(tmp_path: Path, **finding) -> str:
    base = {"file": "src/auth.py", "line": 14, "severity": "high", "claim": "c"}
    data = {"findings": [{**base, "evidence": "secret_key", **finding}]}
    responses = {"reviewer": json.dumps(data), "security": {"findings": []}}
    responses["adversarial"] = {"findings": []}
    path = tmp_path / "fake.json"
    path.write_text(json.dumps({"responses": responses}))
    return f"fake://{path}"


def _review(tmp_path: Path, *args: str) -> int:
    dirs = ["--checkpoint-dir", str(tmp_path / "c"), "--reports-dir", str(tmp_path / "r")]
    return main([*args, *dirs])


def test_lone_surrogate_in_a_claim_is_inconclusive_and_the_thread_resumes(tmp_path: Path, capsys):
    """#57: the response is refused by the validation and never reaches the checkpoint."""
    model = _fixture(tmp_path, claim="bad \ud800 x")
    assert _review(tmp_path, "run", DIFF, "--thread", "t", "--model", model) == 0
    assert "reviewer: inconclusive attempts=2" in capsys.readouterr().out
    assert _review(tmp_path, "resume", "t", "--approve") == 0


def test_finding_with_a_rejected_path_reaches_the_gate_with_an_error_record(tmp_path: Path):
    """#8, S13."""
    model = _fixture(tmp_path, file="../x")
    assert _review(tmp_path, "run", DIFF, "--thread", "t", "--model", model) == 0
    event = json.loads((tmp_path / "r" / "t.jsonl").read_text().splitlines()[0])
    assert event["mcp_tool_calls"] == [
        {"tool": "read_diff_hunk", "file": None, "file_len": 4, "line": 14, "result": "error"}
    ]


def test_refusal_hints_at_the_reports_dir_only_when_it_has_no_evidence(tmp_path: Path, capsys):
    """#64."""
    assert _review(tmp_path, "run", DIFF, "--thread", "t", "--model", _fixture(tmp_path)) == 0
    hint = "or repeat with the --reports-dir of the run"
    ckpt = ["--checkpoint-dir", str(tmp_path / "c")]
    assert main(["resume", "t", "--approve", *ckpt, "--reports-dir", str(tmp_path / "x")]) == 1
    assert hint in capsys.readouterr().err
    (tmp_path / "r" / "t.jsonl").write_text("")
    assert _review(tmp_path, "resume", "t", "--approve") == 1
    assert hint not in capsys.readouterr().err


@pytest.mark.parametrize("dangling", [False, True])
def test_stats_creates_nothing_and_shows_no_raw_errno(tmp_path: Path, capsys, dangling: bool):
    """#65."""
    reports = tmp_path / "reports"
    if dangling:
        reports.symlink_to(tmp_path / "missing")
    assert main(["stats", "t", "--reports-dir", str(reports)]) == 1
    assert capsys.readouterr().err == "review: no stats for thread t\n"
    assert not reports.exists()
    assert not (tmp_path / "missing").exists()


def test_redact_model_spec():
    assert redact_model_spec("openai://user:secret@host/p?key=k") == "openai://host/p"
    assert redact_model_spec("fake:///home/me/x.json") == "fake://<redacted>"
    assert redact_model_spec("openai://user:secret@[bad/p") == "openai://<redacted>"


def test_provider_error_is_kept_in_the_outcome():
    def down(node, prompt):
        raise RuntimeError("provider down")

    outcome = common.call_node_model("reviewer", "p", down)
    assert (outcome.status, outcome.attempts, outcome.error) == ("inconclusive", 2, "provider down")


@pytest.mark.parametrize(
    "char", ["\ufe0f", "\U000e0100", "\u180b", "\u17b4", "\u2065", "\u206f", "\ufff0", "\U0001d173"]
)
def test_show_escapes_the_default_ignorable_characters(char: str):
    """#61."""
    assert escape_control_chars(char).startswith("\\")
