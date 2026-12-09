"""Black-box acceptance tests for epic I5 (issues #40, #42 to #45, docs/desenho/I5.md, 4abc11b).

Only the CLI, its stdout/stderr/exit code and the files of the reports and checkpoint
dirs (and their modes) are used. No network: the provider is always `fake://`.

A-I5-1 to A-I5-7 are [novo]: they are `pending` = xfail(strict=True,
raises=AssertionError), and the dev removes the mark in the I5 PR, item by item.
A-I5-8 is [guarda] (passes on `main`) and has no mark. Preparation steps that already
work on `main` fail with `pytest.fail` (via `prep`), never with AssertionError, so a
broken setup is a hard failure and not an "expected failure" (docs/arquitetura.md,
ADR-008). The permission test is skipped for root, which bypasses file modes.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).parent.parent
FIXTURES_DIR = Path(__file__).parent / "acceptance_data"
NODES = ("reviewer", "security", "adversarial")

VULNERABLE_DIFF = ROOT / "examples" / "vulnerable.diff"
QUICKSTART_FIXTURE = ROOT / "examples" / "fake_model_quickstart.json"
BIDI_FIXTURE = FIXTURES_DIR / "fake_model_bidi.json"

# The reviewer claim of fake_model_bidi.json: RLO, PDF and LINE SEPARATOR (escapes only,
# never the raw characters in this file).
BIDI_CLAIM = "safe \u202eevil\u202c x\u2028y"
BIDI_CHARS = ("\u202e", "\u202c", "\u2028")
BIDI_ESCAPED = ("\\u202e", "\\u202c", "\\u2028")

FENCE = re.compile(r"^`{3,}$")

pending = pytest.mark.xfail(strict=True, raises=AssertionError, reason="pendente: épico I5")
not_root = pytest.mark.skipif(
    hasattr(os, "geteuid") and os.geteuid() == 0,
    reason="root bypasses file modes, so a read-only checkpoint is not read-only",
)


def _env() -> dict[str, str]:
    run_env = os.environ.copy()
    for var in ("REVIEW_API_KEY", "REVIEW_BASE_URL", "REVIEW_MODEL", "LANGGRAPH_STRICT_MSGPACK"):
        run_env.pop(var, None)
    return run_env


def cli(args: list[str], umask: int = -1) -> subprocess.CompletedProcess:
    """The CLI in a subprocess; `umask` (when given) is set in the child only."""
    return subprocess.run(
        ["uv", "run", "python", "src/review_graph/cli.py", *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        cwd=ROOT,
        env=_env(),
        check=False,
        timeout=120,
        umask=umask,
    )


def prep(result: subprocess.CompletedProcess, what: str) -> None:
    """Preparation step of a pending test: a failure here is never an expected failure."""
    if result.returncode != 0:
        pytest.fail(
            f"preparation step {what} failed ({result.returncode}):\n{result.stdout}\n{result.stderr}"
        )


def show_res(res: subprocess.CompletedProcess) -> str:
    return f"exit {res.returncode}\nstdout:\n{res.stdout}\nstderr:\n{res.stderr}"


def fake(path: Path) -> str:
    return f"fake://{path}"


def parse_jsonl(path: Path) -> list[dict[str, Any]]:
    """The JSON objects of a .jsonl, skipping lines that are not objects."""
    events: list[dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            value = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(value, dict):
            events.append(value)
    return events


def tree(base: Path) -> set[str]:
    """Every path under `base`, relative to it (dirs included)."""
    return {str(p.relative_to(base)) for p in base.rglob("*")}


def quickstart_evidences() -> list[str]:
    data = json.loads(QUICKSTART_FIXTURE.read_text(encoding="utf-8"))
    return [data["responses"][n]["findings"][0]["evidence"] for n in NODES]


class Workspace:
    """Per-test checkpoint and reports dirs, as the PA would lay them out."""

    def __init__(self, base: Path, create: bool = True) -> None:
        base.mkdir(parents=True, exist_ok=True)
        self.base = base
        self.ckpt = base / "checkpoints"
        self.reports = base / "reports"
        if create:
            self.ckpt.mkdir()
            self.reports.mkdir()

    @property
    def db(self) -> Path:
        return self.ckpt / "checkpoints.db"

    def dirs(self, reports: Path | None = None) -> list[str]:
        return ["--checkpoint-dir", str(self.ckpt), "--reports-dir", str(reports or self.reports)]

    def run(self, thread: str, model: str | None, umask: int = -1, reports: Path | None = None):
        extra = ["--model", model] if model else []
        args = ["run", str(VULNERABLE_DIFF), "--thread", thread, *self.dirs(reports), *extra]
        return cli(args, umask)

    def resume(self, thread: str, model: str | None, umask: int = -1):
        extra = ["--model", model] if model else []
        return cli(["resume", thread, "--approve", *self.dirs(), *extra], umask)

    def show(self, thread: str):
        return cli(["show", thread, "--checkpoint-dir", str(self.ckpt)])

    def jsonl(self, thread: str) -> Path:
        return self.reports / f"{thread}.jsonl"

    def md(self, thread: str) -> Path:
        return self.reports / f"{thread}.md"

    def decisions(self, thread: str) -> list[dict[str, Any]]:
        return [e for e in parse_jsonl(self.jsonl(thread)) if e.get("event") == "human_decision"]


@pytest.fixture
def ws(tmp_path: Path) -> Workspace:
    return Workspace(tmp_path / "ws")


# ------------------------------------------------------------------ I5.1 (#40)


@pending
def test_A_I5_1_md_mode_follows_umask(ws: Workspace):
    """A-I5-1 (I5.1, #40): with umask 022 in the subprocess, run and resume --approve of
    the quickstart leave the .md with mode 644, the same as the .jsonl."""
    thread = "pr40-a1b2c3d4"
    prep(ws.run(thread, fake(QUICKSTART_FIXTURE), umask=0o022), "run")
    prep(ws.resume(thread, fake(QUICKSTART_FIXTURE), umask=0o022), "resume --approve")
    if not ws.md(thread).is_file() or not ws.jsonl(thread).is_file():
        pytest.fail(f"approve wrote no .md/.jsonl: {sorted(tree(ws.reports))}")
    md_mode = ws.md(thread).stat().st_mode & 0o777
    jsonl_mode = ws.jsonl(thread).stat().st_mode & 0o777
    assert md_mode == 0o644, oct(md_mode)
    assert md_mode == jsonl_mode, (oct(md_mode), oct(jsonl_mode))


# ------------------------------------------------------------------ I5.3 (#42)


@pending
@pytest.mark.parametrize("command", ["show", "run", "resume"])
def test_A_I5_2_corrupt_checkpoint_has_no_traceback(ws: Workspace, command: str):
    """A-I5-2 (I5.3, #42): with a checkpoints.db that is not SQLite, show, run and
    resume --approve (one leg each) exit 1 with `review: cannot use checkpoint <db>`
    and no traceback; the run leaves no file in the reports dir."""
    thread = "pr42-b2c3d4e5"
    ws.db.write_bytes(b"this is not a sqlite database, just text. " * 4)
    if command == "show":
        res = ws.show(thread)
    elif command == "run":
        res = ws.run(thread, fake(QUICKSTART_FIXTURE))
    else:
        res = ws.resume(thread, fake(QUICKSTART_FIXTURE))
    assert res.returncode == 1, show_res(res)
    assert f"review: cannot use checkpoint {ws.db}" in res.stderr, show_res(res)
    assert "Traceback" not in res.stderr, show_res(res)
    if command == "run":
        assert tree(ws.reports) == set(), sorted(tree(ws.reports))


@pending
@not_root
def test_A_I5_3_readonly_checkpoint_is_repeatable(ws: Workspace):
    """A-I5-3 (I5.3, #42): with a thread waiting at the gate and checkpoints.db at 444,
    resume --approve exits 1 with `cannot use checkpoint` and no traceback; with every
    checkpoints.db* back to 644, the same call exits 0 and the .jsonl has exactly one
    human_decision."""
    thread = "pr42-c3d4e5f6"
    prep(ws.run(thread, fake(QUICKSTART_FIXTURE)), "run")
    if not ws.db.is_file():
        pytest.fail(f"run left no checkpoints.db: {sorted(tree(ws.ckpt))}")
    ws.db.chmod(0o444)
    try:
        res = ws.resume(thread, fake(QUICKSTART_FIXTURE))
    finally:
        # The WAL files the failed call may create are born with the db mode (444).
        for path in ws.ckpt.glob("checkpoints.db*"):
            path.chmod(0o644)
    assert res.returncode == 1, show_res(res)
    assert f"review: cannot use checkpoint {ws.db}" in res.stderr, show_res(res)
    assert "Traceback" not in res.stderr, show_res(res)
    assert not ws.md(thread).exists(), sorted(tree(ws.reports))
    assert not any(e.get("event") == "human_decision" for e in parse_jsonl(ws.jsonl(thread)))

    res = ws.resume(thread, fake(QUICKSTART_FIXTURE))
    assert res.returncode == 0, show_res(res)
    assert len(ws.decisions(thread)) == 1, ws.jsonl(thread).read_text(encoding="utf-8")


@pending
def test_A_I5_4_checkpoint_dir_is_a_file_creates_nothing(tmp_path: Path):
    """A-I5-4 (I5.3, #42): with --checkpoint-dir pointing to a file and a --reports-dir
    that does not exist, run exits 1 with `cannot write to checkpoint dir` and the
    reports dir still does not exist (nothing is created)."""
    ws = Workspace(tmp_path / "ws", create=False)
    ws.ckpt.write_text("not a directory\n", encoding="utf-8")
    nested = ws.base / "a" / "b" / "reports"
    before = tree(ws.base)
    res = ws.run("pr42-d4e5f6a7", fake(QUICKSTART_FIXTURE), reports=nested)
    assert res.returncode == 1, show_res(res)
    assert f"review: cannot write to checkpoint dir: {ws.ckpt}" in res.stderr, show_res(res)
    assert "Traceback" not in res.stderr, show_res(res)
    assert not nested.exists(), sorted(tree(ws.base))
    assert tree(ws.base) == before, sorted(tree(ws.base))


# ------------------------------------------------------------------ I5.4 (#43)


@pending
def test_A_I5_5_show_escapes_bidi_md_stays_raw(ws: Workspace):
    """A-I5-5 (I5.4, #43): after a run with fake_model_bidi.json, show prints the
    escapes `\\u202e`, `\\u202c` and `\\u2028` and none of those characters; after the
    approve, the .md has the raw characters (the .md does not escape)."""
    thread = "pr43-e5f6a7b8"
    prep(ws.run(thread, fake(BIDI_FIXTURE)), "run")
    res = ws.show(thread)
    assert res.returncode == 0, show_res(res)
    for escaped in BIDI_ESCAPED:
        assert escaped in res.stdout, (escaped, ascii(res.stdout))
    for char in BIDI_CHARS:
        assert char not in res.stdout, (ascii(char), ascii(res.stdout))
    assert "safe \\u202eevil\\u202c x\\u2028y" in res.stdout, ascii(res.stdout)

    prep(ws.resume(thread, fake(BIDI_FIXTURE)), "resume --approve")
    text = ws.md(thread).read_text(encoding="utf-8")
    assert BIDI_CLAIM in text, ascii(text)


# ------------------------------------------------------------------ I5.5 (#44)


def _fenced_evidences(text: str) -> list[str]:
    """Each `Evidence:` of the report, read as the contract says: `Evidence:` alone on
    its line, a line of only backticks (3+), the evidence, and a line with the same fence."""
    lines = text.split("\n")
    starts = [i for i, line in enumerate(lines) if line.startswith("Evidence:")]
    assert len(starts) == 3, text
    evidences: list[str] = []
    for i in starts:
        assert lines[i] == "Evidence:", (i, lines[i])
        fence = lines[i + 1]
        assert FENCE.match(fence), (i + 1, fence)
        close = next((j for j in range(i + 2, len(lines)) if lines[j] == fence), None)
        assert close is not None, (i, text)
        evidences.append("\n".join(lines[i + 2 : close]))
    return evidences


@pending
def test_A_I5_6_evidence_fence_on_its_own_line(ws: Workspace):
    """A-I5-6 (I5.5, #44): after the quickstart approve, each `Evidence:` of the .md is a
    line by itself, followed by a line of only backticks (3+), the evidence and a line
    with the same fence; show before the approve prints the same text (.md + newline)."""
    thread = "pr44-f6a7b8c9"
    prep(ws.run(thread, fake(QUICKSTART_FIXTURE)), "run")
    shown = ws.show(thread)
    prep(shown, "show")
    prep(ws.resume(thread, fake(QUICKSTART_FIXTURE)), "resume --approve")
    text = ws.md(thread).read_text(encoding="utf-8")
    assert _fenced_evidences(text) == quickstart_evidences(), text
    assert shown.stdout == text + "\n", (shown.stdout, text)


# ------------------------------------------------------------------ I5.6 (#45)


@pending
@pytest.mark.parametrize("missing", NODES)
def test_A_I5_7_incomplete_telemetry_is_refused(ws: Workspace, missing: str):
    """A-I5-7 (I5.6, #45): after a quickstart run, with the .jsonl rewritten without the
    line of one node (one leg per node), resume --approve exits 1 with `has incomplete
    telemetry; use a new thread` and the .jsonl gains no human_decision."""
    thread = "pr45-a7b8c9d0"
    prep(ws.run(thread, fake(QUICKSTART_FIXTURE)), "run")
    path = ws.jsonl(thread)
    if not path.is_file():
        pytest.fail(f"run wrote no .jsonl: {sorted(tree(ws.reports))}")
    lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
    kept = []
    for line in lines:
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            event = None
        is_node_line = (
            isinstance(event, dict)
            and event.get("node") == missing
            and event.get("event", "node") == "node"
        )
        if not is_node_line:
            kept.append(line)
    if len(kept) == len(lines):
        pytest.fail(f"no node line for {missing} in the .jsonl:\n{''.join(lines)}")
    path.write_text("".join(kept), encoding="utf-8")

    res = ws.resume(thread, fake(QUICKSTART_FIXTURE))
    assert res.returncode == 1, show_res(res)
    assert f"review: thread {thread} has incomplete telemetry; use a new thread" in res.stderr, (
        show_res(res)
    )
    assert "Traceback" not in res.stderr, show_res(res)
    assert ws.decisions(thread) == [], path.read_text(encoding="utf-8")
    assert not ws.md(thread).exists(), sorted(tree(ws.reports))


def test_A_I5_8_run_without_model_still_resumes(ws: Workspace):
    """A-I5-8 [guarda] (I5.6, #45): a run without --model (no node telemetry) still
    accepts resume --approve, with exit 0 and one human_decision."""
    thread = "pr45-b8c9d0e1"
    prep(ws.run(thread, None), "run without --model")
    res = ws.resume(thread, None)
    assert res.returncode == 0, show_res(res)
    assert len(ws.decisions(thread)) == 1, ws.jsonl(thread).read_text(encoding="utf-8")
