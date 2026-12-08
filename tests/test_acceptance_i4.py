"""Black-box acceptance tests for epic I4 (issues #25 to #35, docs/desenho/I4.md, revised in bc68f9a).

Only the CLI, its stdout/stderr/exit code and the files the design names as
outputs (`<reports-dir>/<thread>.md`, `<reports-dir>/<thread>.jsonl`, the
existence of the checkpoint and reports dirs and the two READMEs) are used.
No network: the provider is always `fake://`.

Every item of the design's acceptance list was [novo] and entered as `pending`
= xfail(strict=True, raises=AssertionError); the I4 PR removed the marks, and
I4.12 (#37) reinforced A-I4-2, 7, 11 and 13. Preparation steps that already work on `main` fail
with `pytest.fail` (via `prep`), never with AssertionError, so a broken setup is
a hard failure and not an "expected failure" (docs/arquitetura.md, ADR-008).
"""

from __future__ import annotations

import json
import os
import shlex
import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).parent.parent
FIXTURES_DIR = Path(__file__).parent / "acceptance_data"
NODES = ("reviewer", "security", "adversarial")

VULNERABLE_DIFF = ROOT / "examples" / "vulnerable.diff"
QUICKSTART_FIXTURE = ROOT / "examples" / "fake_model_quickstart.json"
OFF_BY_ONE = FIXTURES_DIR / "fake_model_real_round_off_by_one.json"
FILE_LEAK = FIXTURES_DIR / "fake_model_file_leak.json"
CONTROL_CHARS = FIXTURES_DIR / "fake_model_control_chars.json"
LEAK = "LEAK-7f3a-not-a-path"

# The quickstart lines of the README, literally (A-I3-9).
QS_RUN = (
    "uv run review run examples/vulnerable.diff --thread demo1"
    " --model fake://examples/fake_model_quickstart.json"
)
QS_RESUME = (
    "uv run review resume demo1 --approve --model fake://examples/fake_model_quickstart.json"
)
QS_SHOW = "uv run review show demo1"

README_LITERALS = (
    "review show <id>",
    "cannot write evidence",
    "cannot write telemetry",
    "diff is a directory",
    "diff is not valid UTF-8",
    "file_len",
)
STATS_HEADER = "node\tattempts\tlatency_ms\ttokens\tresult"

pending = pytest.mark.xfail(strict=True, raises=AssertionError, reason="pendente: épico I4")


def _env() -> dict[str, str]:
    run_env = os.environ.copy()
    for var in ("REVIEW_API_KEY", "REVIEW_BASE_URL", "REVIEW_MODEL", "LANGGRAPH_STRICT_MSGPACK"):
        run_env.pop(var, None)
    return run_env


def _exec(argv: list[str], extra_env: dict[str, str] | None = None) -> subprocess.CompletedProcess:
    env = _env()
    env.update(extra_env or {})
    return subprocess.run(
        argv,
        capture_output=True,
        text=True,
        cwd=ROOT,
        env=env,
        check=False,
        timeout=120,
    )


def cli(args: list[str]) -> subprocess.CompletedProcess:
    return _exec(["uv", "run", "python", "src/review_graph/cli.py", *args])


def review(args: list[str], extra_env: dict[str, str] | None = None) -> subprocess.CompletedProcess:
    """The installed `review` entry point, as the README and the PA call it."""
    return _exec(["uv", "run", "review", *args], extra_env)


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


def valid_events(path: Path) -> list[dict[str, Any]]:
    """The JSON objects of a .jsonl, skipping lines that are not objects."""
    events: list[dict[str, Any]] = []
    for line in path.read_text().splitlines():
        try:
            value = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(value, dict):
            events.append(value)
    return events


def report_findings(text: str) -> list[str]:
    return [line for line in text.splitlines() if line.startswith("File: ")]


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

    def dirs(self) -> list[str]:
        return ["--checkpoint-dir", str(self.ckpt), "--reports-dir", str(self.reports)]

    def run(self, thread: str, model: str, diff: Path = VULNERABLE_DIFF):
        return cli(["run", str(diff), "--thread", thread, *self.dirs(), "--model", model])

    def resume(self, thread: str, flag: str, model: str):
        return cli(["resume", thread, flag, *self.dirs(), "--model", model])

    def stats(self, thread: str):
        return cli(["stats", thread, *self.dirs()])

    def show(self, thread: str):
        """`show` takes no --reports-dir. Its reports dir is set by the environment, pointed
        at this workspace, so a show that wrote a file would write it here, where the
        tests look (B1, review of PR #46)."""
        return review(
            ["show", thread, "--checkpoint-dir", str(self.ckpt)],
            extra_env={"HITL_REPORTS_DIR": str(self.reports)},
        )

    def quickstart(self, line: str):
        """Run one README quickstart line, adding only this workspace's dirs."""
        argv = shlex.split(line)
        if argv[:3] != ["uv", "run", "review"]:
            pytest.fail(f"not a quickstart line: {line}")
        return review([*argv[3:], *self.dirs()])

    def jsonl(self, thread: str) -> Path:
        return self.reports / f"{thread}.jsonl"

    def md(self, thread: str) -> Path:
        return self.reports / f"{thread}.md"

    def decisions(self, thread: str) -> list[dict[str, Any]]:
        return [e for e in valid_events(self.jsonl(thread)) if e.get("event") == "human_decision"]


@pytest.fixture
def ws(tmp_path: Path) -> Workspace:
    return Workspace(tmp_path / "ws")


def _approve_with_md_as_dir(ws: Workspace, thread: str) -> subprocess.CompletedProcess:
    """Quickstart run, `<thread>.md` created as a directory, then resume --approve."""
    prep(ws.run(thread, fake(QUICKSTART_FIXTURE)), "run")
    ws.md(thread).mkdir()
    return ws.resume(thread, "--approve", fake(QUICKSTART_FIXTURE))


# ------------------------------------------------------------------ tests


class TestI4Evidence:
    def test_A_I4_1_evidence_write_failure_is_repeatable(self, ws: Workspace):
        """A-I4-1 (I4.1, #25): with <thread>.md as a directory, resume --approve exits 1
        with `cannot write evidence` and no traceback; after removing the directory the
        same resume --approve exits 0, the .md has 3 `File:` lines and the .jsonl has
        exactly one human_decision."""
        thread = "pr25-a1b2c3d4"
        res = _approve_with_md_as_dir(ws, thread)
        assert res.returncode == 1, show_res(res)
        assert "cannot write evidence" in res.stderr, show_res(res)
        assert "Traceback" not in res.stderr, show_res(res)
        ws.md(thread).rmdir()
        res = ws.resume(thread, "--approve", fake(QUICKSTART_FIXTURE))
        assert res.returncode == 0, show_res(res)
        assert ws.md(thread).is_file(), list(ws.reports.iterdir())
        text = ws.md(thread).read_text()
        assert len(report_findings(text)) == 3, text
        assert len(ws.decisions(thread)) == 1, ws.jsonl(thread).read_text()

    def test_A_I4_2_recovery_refuses_a_different_decision(self, ws: Workspace):
        """A-I4-2 (I4.1, #25): in the state of A-I4-1, before removing the directory,
        resume --reject exits 1 with `was decided as approve` and writes nothing.
        After the directory is removed, the same approve recovers the evidence
        without a second human_decision (I4.12, #37)."""
        thread = "pr25-a1b2c3d4"
        res = _approve_with_md_as_dir(ws, thread)
        assert res.returncode == 1, show_res(res)
        jsonl_before = ws.jsonl(thread).read_bytes()
        res = ws.resume(thread, "--reject", fake(QUICKSTART_FIXTURE))
        assert res.returncode == 1, show_res(res)
        assert "was decided as approve" in res.stderr, show_res(res)
        # The refusal writes nothing: no human_decision, no .md (I4.12, #37).
        assert ws.decisions(thread) == [], ws.jsonl(thread).read_text()
        assert ws.jsonl(thread).read_bytes() == jsonl_before, "the refusal changed the .jsonl"
        assert ws.md(thread).is_dir(), "the refusal replaced the .md directory"
        # The refusal leaves the recovery open: with the directory gone, the same approve
        # records the evidence and still leaves exactly one human_decision (I4.12, #37).
        ws.md(thread).rmdir()
        res = ws.resume(thread, "--approve", fake(QUICKSTART_FIXTURE))
        assert res.returncode == 0, show_res(res)
        assert "evidence recovered" in res.stderr, show_res(res)
        assert ws.md(thread).is_file(), list(ws.reports.iterdir())
        assert len(ws.decisions(thread)) == 1, ws.jsonl(thread).read_text()


class TestI4DiffReading:
    def test_A_I4_3_missing_diff_creates_nothing(self, tmp_path: Path):
        """A-I4-3 (I4.2, #26): run with a missing diff and missing --checkpoint-dir and
        --reports-dir exits 1 with `diff file not found`; neither dir is created."""
        ws = Workspace(tmp_path / "ws", create=False)
        res = ws.run("pr26-a1b2c3d4", fake(QUICKSTART_FIXTURE), diff=tmp_path / "nope.diff")
        assert res.returncode == 1, show_res(res)
        assert "diff file not found" in res.stderr, show_res(res)
        assert not ws.ckpt.exists(), "checkpoint dir created"
        assert not ws.reports.exists(), "reports dir created"

    def test_A_I4_4_diff_directory(self, tmp_path: Path):
        """A-I4-4 (I4.7, #31): a run whose diff is a directory exits 1 with
        `review: diff is a directory:`, no traceback, and creates no dir."""
        ws = Workspace(tmp_path / "ws", create=False)
        diff_dir = tmp_path / "a-dir.diff"
        diff_dir.mkdir()
        res = ws.run("pr31-a1b2c3d4", fake(QUICKSTART_FIXTURE), diff=diff_dir)
        assert res.returncode == 1, show_res(res)
        assert "review: diff is a directory:" in res.stderr, show_res(res)
        assert "Traceback" not in res.stderr, show_res(res)
        assert not ws.ckpt.exists(), "checkpoint dir created"
        assert not ws.reports.exists(), "reports dir created"

    def test_A_I4_5_diff_not_utf8(self, tmp_path: Path):
        """A-I4-5 (I4.7, #31): a run with a Latin-1 diff exits 1 with
        `review: diff is not valid UTF-8:` and creates no dir."""
        ws = Workspace(tmp_path / "ws", create=False)
        diff = tmp_path / "latin1.diff"
        diff.write_bytes(
            b"diff --git a/src/x.py b/src/x.py\n--- a/src/x.py\n+++ b/src/x.py\n"
            b"@@ -0,0 +1,1 @@\n+name = 'caf\xe9'\n"
        )
        res = ws.run("pr31-deadbeef", fake(QUICKSTART_FIXTURE), diff=diff)
        assert res.returncode == 1, show_res(res)
        assert "review: diff is not valid UTF-8:" in res.stderr, show_res(res)
        assert "Traceback" not in res.stderr, show_res(res)
        assert not ws.ckpt.exists(), "checkpoint dir created"
        assert not ws.reports.exists(), "reports dir created"


class TestI4ThreadIdentity:
    @pytest.mark.parametrize("left", ["jsonl_and_md", "md_only"])
    def test_A_I4_6_run_refuses_thread_with_evidence(self, ws: Workspace, left: str):
        """A-I4-6 (I4.6, #30): after the quickstart up to --approve, deleting only the
        --checkpoint-dir and running the same run again exits 1 (`already exists`) and
        leaves the bytes of <thread>.jsonl and <thread>.md unchanged; the same holds
        with only the .md left (one leg per case)."""
        prep(ws.quickstart(QS_RUN), "quickstart run")
        prep(ws.quickstart(QS_RESUME), "quickstart resume")
        shutil.rmtree(ws.ckpt)
        if left == "md_only":
            ws.jsonl("demo1").unlink()
        md_before = ws.md("demo1").read_bytes()
        jsonl_before = ws.jsonl("demo1").read_bytes() if left == "jsonl_and_md" else None
        res = ws.quickstart(QS_RUN)
        assert res.returncode == 1, show_res(res)
        assert "already exists" in res.stderr, show_res(res)
        assert ws.md("demo1").read_bytes() == md_before
        if jsonl_before is None:
            assert not ws.jsonl("demo1").exists(), "run wrote a new .jsonl"
        else:
            assert ws.jsonl("demo1").read_bytes() == jsonl_before

    def test_A_I4_7_resume_refuses_waiting_thread_with_verdict(self, tmp_path: Path):
        """A-I4-7 (I4.6, #30): a waiting thread (checkpoint B, reports R2) into whose R2
        the .jsonl of a same-named thread already approved in R1 is copied: resume
        exits 1 (`is not waiting at human_gate`)."""
        thread = "pr30-a1b2c3d4"
        first = Workspace(tmp_path / "first")
        prep(first.run(thread, fake(QUICKSTART_FIXTURE)), "run in R1")
        prep(first.resume(thread, "--approve", fake(QUICKSTART_FIXTURE)), "approve in R1")
        if not first.decisions(thread):
            pytest.fail("R1 .jsonl has no human_decision")
        second = Workspace(tmp_path / "second")
        prep(second.run(thread, fake(QUICKSTART_FIXTURE)), "run in B/R2")
        shutil.copyfile(first.jsonl(thread), second.jsonl(thread))
        jsonl_before = second.jsonl(thread).read_bytes()
        res = second.resume(thread, "--approve", fake(QUICKSTART_FIXTURE))
        assert res.returncode == 1, show_res(res)
        assert "is not waiting at human_gate" in res.stderr, show_res(res)
        assert not second.md(thread).exists(), list(second.reports.iterdir())
        # Exit 1 writes nothing: the R2 .jsonl keeps its bytes (I4.12, #37).
        assert second.jsonl(thread).read_bytes() == jsonl_before, "resume changed the R2 .jsonl"


class TestI4Telemetry:
    def test_A_I4_8_file_outside_diff_not_in_jsonl(self, ws: Workspace):
        """A-I4-8 (I4.4, #28): run with fake_model_file_leak.json and vulnerable.diff.
        The .jsonl does not contain LEAK-7f3a-not-a-path; the reviewer event has a
        dropped_findings item with reason file_not_in_diff, file None and file_len 20,
        and an mcp_tool_calls item with file None."""
        thread = "pr28-a1b2c3d4"
        prep(ws.run(thread, fake(FILE_LEAK)), "run")
        raw = ws.jsonl(thread).read_text()
        assert LEAK not in raw, "file name outside the diff leaked into the .jsonl"
        reviewer = [e for e in valid_events(ws.jsonl(thread)) if e.get("node") == "reviewer"]
        assert len(reviewer) == 1, raw
        dropped = reviewer[0].get("dropped_findings") or []
        matching = [d for d in dropped if d.get("reason") == "file_not_in_diff"]
        assert len(matching) == 1, dropped
        assert "file" in matching[0] and matching[0]["file"] is None, matching[0]
        assert matching[0].get("file_len") == len(LEAK) == 20, matching[0]
        calls = reviewer[0].get("mcp_tool_calls") or []
        assert len(calls) == 1, calls
        assert "file" in calls[0] and calls[0]["file"] is None, calls[0]

    def test_A_I4_9_stats_ignores_invalid_lines(self, ws: Workspace):
        """A-I4-9 (I4.8, #32): after a quickstart, appending `[1]` and `{cortado` to the
        .jsonl, stats exits 0 with the three node rows and stderr has
        `ignored 2 invalid line(s)`."""
        prep(ws.quickstart(QS_RUN), "quickstart run")
        prep(ws.quickstart(QS_RESUME), "quickstart resume")
        path = ws.jsonl("demo1")
        text = path.read_text()
        if not text.endswith("\n"):
            pytest.fail(".jsonl does not end with a newline after the quickstart")
        path.write_text(text + "[1]\n{cortado\n")
        res = ws.stats("demo1")
        assert res.returncode == 0, show_res(res)
        lines = res.stdout.splitlines()
        assert lines and lines[0] == STATS_HEADER, show_res(res)
        assert [line.split("\t")[0] for line in lines[1:]] == list(NODES), show_res(res)
        assert "ignored 2 invalid line(s)" in res.stderr, show_res(res)


class TestI4Report:
    def test_A_I4_10_report_deduplicates_findings(self, ws: Workspace):
        """A-I4-10 (I4.9, #33): run and resume --approve with
        fake_model_real_round_off_by_one.json: the .md has exactly two `File:` lines
        (src/auth.py:14 and src/auth.py:16), each followed by `Reported: 3 times`."""
        thread = "pr33-a1b2c3d4"
        prep(ws.run(thread, fake(OFF_BY_ONE)), "run")
        prep(ws.resume(thread, "--approve", fake(OFF_BY_ONE)), "resume --approve")
        lines = ws.md(thread).read_text().splitlines()
        idx = [i for i, line in enumerate(lines) if line.startswith("File: ")]
        assert sorted(lines[i] for i in idx) == [
            "File: src/auth.py:14",
            "File: src/auth.py:16",
        ], "\n".join(lines)
        for i in idx:
            nxt = lines[i + 1] if i + 1 < len(lines) else ""
            assert nxt == "Reported: 3 times", (lines[i], nxt)

    def test_A_I4_11_show_prints_the_report_approve_writes(self, ws: Workspace):
        """A-I4-11 (I4.10, #34): after the quickstart run, show exits 0 with three
        `File:` lines; resume --approve then writes a .md equal to show's stdout
        without the final newline. show writes neither the .jsonl nor the .md."""
        prep(ws.quickstart(QS_RUN), "quickstart run")
        jsonl_before = ws.jsonl("demo1").read_bytes()
        listing_before = sorted(ws.reports.iterdir())
        shown = ws.show("demo1")
        assert shown.returncode == 0, show_res(shown)
        assert len(report_findings(shown.stdout)) == 3, show_res(shown)
        # show only reads (design section 8; I4.12, #37). Its reports dir is this workspace's
        # (see Workspace.show), so a write by show lands where these asserts look.
        assert ws.jsonl("demo1").read_bytes() == jsonl_before, "show changed the .jsonl"
        assert not ws.md("demo1").exists(), "show wrote the .md"
        assert sorted(ws.reports.iterdir()) == listing_before, "show wrote into the reports dir"
        prep(ws.quickstart(QS_RESUME), "quickstart resume")
        assert shown.stdout.endswith("\n"), repr(shown.stdout[-20:])
        assert ws.md("demo1").read_text() == shown.stdout[:-1]

    def test_A_I4_11_show_unknown_thread(self, tmp_path: Path):
        """A-I4-11 (I4.10, #34), own leg (I4.12, #37): show of an unknown thread exits 1
        with `unknown thread` and does not create the checkpoint dir."""
        ghost = Workspace(tmp_path / "ghost", create=False)
        res = ghost.show("demo1")
        assert res.returncode == 1, show_res(res)
        assert "unknown thread" in res.stderr, show_res(res)
        assert not ghost.ckpt.exists(), "show created the checkpoint dir"

    def test_A_I4_12_show_escapes_control_characters(self, ws: Workspace):
        """A-I4-12 (I4.10, #34): run with fake_model_control_chars.json; show's stdout
        does not contain the byte \\x1b and contains the text `\\x1b[31m`."""
        thread = "pr34-a1b2c3d4"
        prep(ws.run(thread, fake(CONTROL_CHARS)), "run")
        res = ws.show(thread)
        assert res.returncode == 0, show_res(res)
        assert "\x1b" not in res.stdout, repr(res.stdout)
        assert "\\x1b[31m" in res.stdout, res.stdout


class TestI4Docs:
    @pytest.mark.parametrize("name", ["README.md", "README.pt_BR.md"])
    def test_A_I4_13_readme_documents_i4(self, name: str):
        """A-I4-13 (docs, #34 and item 9), one leg per README (I4.12, #37): the README
        carries `review show <id>`, the new error messages and `file_len`."""
        text = (ROOT / name).read_text()
        missing = [lit for lit in README_LITERALS if lit not in text]
        assert not missing, f"{name}: missing {missing}"

    @pytest.mark.parametrize("name", ["README.md", "README.pt_BR.md"])
    def test_A_I4_13_quickstart_show_between_run_and_resume(self, name: str):
        """A-I4-13 (docs, design section 9), own leg (I4.12, #37): the quickstart line
        `uv run review show demo1` comes after the run line and before the resume line."""
        lines = [line.strip() for line in (ROOT / name).read_text().splitlines()]
        assert QS_RUN in lines, f"{name}: quickstart line {QS_RUN!r} missing"
        assert QS_SHOW in lines, f"{name}: quickstart line {QS_SHOW!r} missing"
        assert QS_RESUME in lines, f"{name}: quickstart line {QS_RESUME!r} missing"
        # Each line appears once, so the order below is not decided by a first occurrence.
        for x in (QS_RUN, QS_SHOW, QS_RESUME):
            assert lines.count(x) == 1, (name, x, lines.count(x))
        i_run, i_show, i_resume = (lines.index(x) for x in (QS_RUN, QS_SHOW, QS_RESUME))
        assert i_run < i_show < i_resume, (name, i_run, i_show, i_resume)
