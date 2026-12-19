"""Black-box acceptance tests for epic I6 (issues #55, #56, #52, #47, docs/desenho/I6.md, d54c00d).

Only the CLI, its stdout/stderr/exit code and the files of the reports and checkpoint
dirs are used. No network: the provider is always `fake://`.

The [novo] items are `pending` = xfail(strict=True, raises=AssertionError), and the dev
removes the mark in the I6 PR, item by item. The two `_guard` tests pass on `main` and
have no mark: the refusal with --reject (A-I6-4, without the reports dir suffix) and the
characters next to the new ranges (A-I6-5). Preparation steps that already work on `main`
fail with `pytest.fail` (via `prep`), never with AssertionError, so a broken setup is a
hard failure and not an "expected failure" (docs/arquitetura.md, ADR-008).
"""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent
FIXTURES_DIR = Path(__file__).parent / "acceptance_data"

VULNERABLE_DIFF = ROOT / "examples" / "vulnerable.diff"
QUICKSTART_FIXTURE = ROOT / "examples" / "fake_model_quickstart.json"
INVISIBLE_FIXTURE = FIXTURES_DIR / "fake_model_invisible.json"

# The claim of fake_model_invisible.json (escapes only, never the raw characters here):
# the characters that I6.3 adds to the class of `show`, then their neighbours outside it.
# U+E0000 is expected escaped because ADR-024 takes the whole tag block; open question 1 of
# docs/desenho/I6.md may still exclude it, and then it moves out of these two tuples.
INVISIBLE_CHARS = (
    "\U000e0000",
    "\U000e0001",
    "\U000e007f",
    "\ufff9",
    "\ufffa",
    "\ufffb",
    "\u180e",
    "\u034f",
    "\u115f",
    "\u1160",
    "\u3164",
    "\uffa0",
)
INVISIBLE_ESCAPED = (
    "\\U000e0000",
    "\\U000e0001",
    "\\U000e007f",
    "\\ufff9",
    "\\ufffa",
    "\\ufffb",
    "\\u180e",
    "\\u034f",
    "\\u115f",
    "\\u1160",
    "\\u3164",
    "\\uffa0",
)
# Below each new range (above, for U+FFF9-U+FFFB), then above each of the others.
NEIGHBOUR_CHARS = (
    "\ufffc",
    "\u180d",
    "\u034e",
    "\u115e",
    "\u3163",
    "\uff9f",
    "\u180f",
    "\u0350",
    "\u1161",
    "\u3165",
    "\uffa1",
    "\U000e0080",
)

pending = pytest.mark.xfail(strict=True, raises=AssertionError, reason="pendente: épico I6")


def cli(args: list[str], raw_newlines: bool = False) -> subprocess.CompletedProcess:
    """The CLI in a subprocess, without any provider configuration from the machine.

    With `raw_newlines`, stdout keeps its \r: text mode would translate it to \n.
    """
    env = os.environ.copy()
    for var in ("REVIEW_API_KEY", "REVIEW_BASE_URL", "REVIEW_MODEL", "LANGGRAPH_STRICT_MSGPACK"):
        env.pop(var, None)
    res = subprocess.run(
        ["uv", "run", "python", "src/review_graph/cli.py", *args],
        capture_output=True,
        cwd=ROOT,
        env=env,
        check=False,
        timeout=120,
    )
    stdout = res.stdout.decode("utf-8")
    if not raw_newlines:
        stdout = stdout.replace("\r\n", "\n").replace("\r", "\n")
    stderr = res.stderr.decode("utf-8")
    return subprocess.CompletedProcess(res.args, res.returncode, stdout, stderr)


def show_res(res: subprocess.CompletedProcess) -> str:
    return f"exit {res.returncode}\nstdout:\n{ascii(res.stdout)}\nstderr:\n{res.stderr}"


def prep(result: subprocess.CompletedProcess, what: str) -> None:
    """Preparation step: a failure here is never an expected failure."""
    if result.returncode != 0:
        pytest.fail(f"preparation step {what} failed:\n{show_res(result)}")


class Workspace:
    """Per-test checkpoint and reports dirs."""

    def __init__(self, base: Path, create: bool = True) -> None:
        base.mkdir(parents=True, exist_ok=True)
        self.base = base
        self.ckpt = base / "checkpoints"
        self.reports = base / "reports"
        if create:
            self.ckpt.mkdir()
            self.reports.mkdir()

    def dirs(self, reports: Path | None = None) -> list[str]:
        return ["--checkpoint-dir", str(self.ckpt), "--reports-dir", str(reports or self.reports)]

    def run(self, thread: str, fixture: Path):
        model = ["--model", f"fake://{fixture}"]
        return cli(["run", str(VULNERABLE_DIFF), "--thread", thread, *self.dirs(), *model])

    def resume(self, thread: str, decision: str = "approve", reports: Path | None = None):
        model = ["--model", f"fake://{QUICKSTART_FIXTURE}"]
        return cli(["resume", thread, f"--{decision}", *self.dirs(reports), *model])

    def show(self, thread: str, raw_newlines: bool = False):
        args = ["show", thread, "--checkpoint-dir", str(self.ckpt)]
        return cli(args, raw_newlines)

    def jsonl(self, thread: str) -> Path:
        return self.reports / f"{thread}.jsonl"

    def md(self, thread: str) -> Path:
        return self.reports / f"{thread}.md"

    def md_text(self, thread: str) -> str:
        """The .md as it is on disk: no newline translation."""
        return self.md(thread).read_bytes().decode("utf-8")


@pytest.fixture
def ws(tmp_path: Path) -> Workspace:
    return Workspace(tmp_path / "ws")


# ------------------------------------------------------------------ I6.1 (#55)


def test_A_I6_1_dangling_checkpoint_dir_creates_nothing(tmp_path: Path):
    """A-I6-1 (I6.1a, #55): with --checkpoint-dir a dangling symlink, run exits 1 with
    `cannot write to checkpoint dir`, and neither the reports dir nor the target of the
    link is created."""
    ws = Workspace(tmp_path / "ws", create=False)
    target = tmp_path / "missing-target"
    ws.ckpt.symlink_to(target)

    res = ws.run("i61-a1b2c3d4", QUICKSTART_FIXTURE)

    assert res.returncode == 1, show_res(res)
    assert "review: cannot write to checkpoint dir" in res.stderr, show_res(res)
    assert "Traceback" not in res.stderr, show_res(res)
    assert not ws.reports.exists(), sorted(ws.reports.iterdir())
    assert not target.exists()


def test_A_I6_2_refusal_names_the_reports_dir_searched(ws: Workspace):
    """A-I6-2 (I6.1b, #55): resume --approve with a --reports-dir that does not exist (so
    the telemetry there is incomplete) names that dir in the refusal."""
    thread = "i61-b2c3d4e5"
    prep(ws.run(thread, QUICKSTART_FIXTURE), "run")
    other = ws.base / "other-reports"

    res = ws.resume(thread, reports=other)

    assert res.returncode == 1, show_res(res)
    expected = (
        f"review: thread {thread} has incomplete telemetry; use a new thread (reports dir: {other})"
    )
    assert expected in res.stderr, show_res(res)
    assert not other.exists(), sorted(other.iterdir())


# ------------------------------------------------------------------ I6.2 (#56)


def _drop_node_line(ws: Workspace, thread: str, node: str) -> str:
    """Run the quickstart and rewrite the .jsonl without the line of `node`."""
    prep(ws.run(thread, QUICKSTART_FIXTURE), "run")
    path = ws.jsonl(thread)
    if not path.is_file():
        pytest.fail("run wrote no .jsonl")
    lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
    kept = [line for line in lines if json.loads(line).get("node") != node]
    if len(kept) != len(lines) - 1:
        pytest.fail(f"expected one node line for {node}:\n{''.join(lines)}")
    path.write_text("".join(kept), encoding="utf-8")
    return "".join(lines)


def test_A_I6_4_reject_with_incomplete_telemetry_is_refused_guard(ws: Workspace):
    """A-I6-4 [guarda] (I6.2, #56): resume --reject of a thread with incomplete telemetry
    exits 1, records nothing and leaves the thread waiting (with the .jsonl restored, the
    approve is still accepted)."""
    thread = "i62-c3d4e5f6"
    original = _drop_node_line(ws, thread, "security")
    truncated = ws.jsonl(thread).read_bytes()

    res = ws.resume(thread, "reject")

    assert res.returncode == 1, show_res(res)
    assert f"review: thread {thread} has incomplete telemetry; use a new thread" in res.stderr, (
        show_res(res)
    )
    assert "Traceback" not in res.stderr, show_res(res)
    assert ws.jsonl(thread).read_bytes() == truncated
    assert not ws.md(thread).exists()

    ws.jsonl(thread).write_text(original, encoding="utf-8")
    again = ws.resume(thread, "approve")
    assert again.returncode == 0, show_res(again)


def test_A_I6_4_reject_refusal_names_the_reports_dir(ws: Workspace):
    """A-I6-4 (I6.2 with I6.1b, #56): the refusal of resume --reject ends with
    `(reports dir: <dir>)`."""
    thread = "i62-d4e5f6a7"
    _drop_node_line(ws, thread, "security")

    res = ws.resume(thread, "reject")

    assert res.returncode == 1, show_res(res)
    expected = (
        f"review: thread {thread} has incomplete telemetry; use a new thread "
        f"(reports dir: {ws.reports})"
    )
    assert expected in res.stderr, show_res(res)


# ------------------------------------------------------------------ I6.3 (#52)


def _shown(ws: Workspace, thread: str) -> str:
    prep(ws.run(thread, INVISIBLE_FIXTURE), "run")
    res = ws.show(thread)
    prep(res, "show")
    return res.stdout


def test_A_I6_5_show_escapes_invisible_characters_md_stays_raw(ws: Workspace):
    """A-I6-5 (I6.3, #52): show prints `\\UNNNNNNNN` or `\\uNNNN` for each character added
    to the class and none of them raw; after the approve, the .md has them raw."""
    thread = "i63-e5f6a7b8"
    shown = _shown(ws, thread)

    assert f"in {' '.join(INVISIBLE_ESCAPED)} out " in shown, ascii(shown)
    for char in INVISIBLE_CHARS:
        assert char not in shown, (ascii(char), ascii(shown))

    prep(ws.resume(thread), "resume --approve")
    text = ws.md_text(thread)
    assert f"in {' '.join(INVISIBLE_CHARS)} out " in text, ascii(text)


def test_A_I6_5_show_keeps_neighbour_characters_guard(ws: Workspace):
    """A-I6-5 [guarda] (I6.3, #52): the characters right outside the new ranges are not
    escaped by show."""
    shown = _shown(ws, "i63-f6a7b8c9")

    assert f" out {' '.join(NEIGHBOUR_CHARS)} end" in shown, ascii(shown)


# ------------------------------------------------------------------ I6.4 (#47)


def _header_lines(text: str) -> list[str]:
    """The lines that Markdown would read as headers, outside the evidence fences."""
    headers: list[str] = []
    fence = None
    for line in text.split("\n"):
        if fence is None and line.startswith("```"):
            fence = line
        elif fence is not None:
            fence = None if line == fence else fence
        elif line.startswith("#"):
            headers.append(line)
    return headers


@pytest.mark.parametrize("newline", ["\n", "\r\n", "\r"], ids=["lf", "crlf", "cr"])
def test_A_I6_6_newline_in_claim_keeps_the_report_structure(
    ws: Workspace, tmp_path: Path, newline: str
):
    """A-I6-6 (I6.4, #47): with the claim `a<newline># Header`, show and the .md have
    `a # Header` on the one title line of the finding and no header of its own."""
    data = json.loads(QUICKSTART_FIXTURE.read_text(encoding="utf-8"))
    finding = data["responses"]["reviewer"]["findings"][0]
    finding["claim"] = f"a{newline}# Header"
    fixture = tmp_path / "newline_claim.json"
    fixture.write_text(json.dumps(data), encoding="utf-8")
    title = f"## {finding['severity'].upper()}: a # Header"
    thread = "i64-a7b8c9d0"

    prep(ws.run(thread, fixture), "run")
    shown = ws.show(thread, raw_newlines=True)
    prep(shown, "show")
    prep(ws.resume(thread), "resume --approve")

    for text in (shown.stdout, ws.md_text(thread)):
        headers = _header_lines(text)
        assert headers.count(title) == 1, ascii(text)
        # The report title, one title per finding and "Node status": nothing else.
        assert len(headers) == 5, ascii(headers)
        assert "\r" not in text, ascii(text)
