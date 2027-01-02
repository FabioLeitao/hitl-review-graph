"""Black-box acceptance tests for I7.1 (issue #72, docs/desenho/I7.1.md).

Only the CLI, its exit code/stdout and the files of the reports dir are used.
No network: the provider is always `fake://`.

A-I7.1-1 to A-I7.1-4 are pending = xfail(strict=True). A-I7.1-5 is [guarda] and has no mark.
Preparation steps fail with `pytest.fail` (via `prep`), never with AssertionError.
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
APPROVE_FIXTURE = FIXTURES_DIR / "fake_model_approve.json"
NOT_JSON_FIXTURE = FIXTURES_DIR / "fake_model_i71_not_json.json"
OFF_SCHEMA_FIXTURE = FIXTURES_DIR / "fake_model_i71_off_schema.json"

# In the invalid reviewer answer of both I7.1 fixtures. Bare ASCII, so JSON never escapes it.
MARKER = "I71MARKERZQ"
NODES = ("reviewer", "security", "adversarial")

pending = pytest.mark.xfail(strict=True, raises=AssertionError, reason="pendente: tarefa I7.1")


def cli(args: list[str]) -> subprocess.CompletedProcess:
    """The CLI in a subprocess, without any provider configuration from the machine."""
    env = os.environ.copy()
    for var in ("REVIEW_API_KEY", "REVIEW_BASE_URL", "REVIEW_MODEL", "LANGGRAPH_STRICT_MSGPACK"):
        env.pop(var, None)
    return subprocess.run(
        ["uv", "run", "python", "src/review_graph/cli.py", *args],
        capture_output=True,
        encoding="utf-8",
        cwd=ROOT,
        env=env,
        check=False,
        timeout=120,
    )


def prep(result: subprocess.CompletedProcess, what: str) -> None:
    """Preparation step: a failure here is never an expected failure."""
    if result.returncode != 0:
        pytest.fail(
            f"preparation step {what} failed: exit {result.returncode}\n"
            f"stdout:\n{result.stdout}\nstderr:\n{result.stderr}"
        )


def review(base: Path, fixture: Path) -> Path:
    """`run` then `resume --approve` on thread "t"; returns the reports dir."""
    reports = base / "reports"
    dirs = ["--checkpoint-dir", str(base / "checkpoints"), "--reports-dir", str(reports)]
    model = ["--model", f"fake://{fixture}"]
    prep(cli(["run", str(VULNERABLE_DIFF), "--thread", "t", *dirs, *model]), "run")
    prep(cli(["resume", "t", "--approve", *dirs, *model]), "resume")
    return reports


def read_text(path: Path) -> str:
    if not path.is_file():
        pytest.fail(f"preparation: {path.name} was not written")
    return path.read_bytes().decode("utf-8")


def node_lines(jsonl: str) -> dict[str, dict]:
    events = [json.loads(line) for line in jsonl.split("\n") if line]
    lines = {e["node"]: e for e in events if e["event"] == "node"}
    if sorted(lines) != sorted(NODES):
        pytest.fail(f"preparation: unexpected node lines {sorted(lines)}")
    return lines


def assert_inconclusive_with_reason(base: Path, fixture: Path, reason: str) -> None:
    jsonl = read_text(review(base, fixture) / "t.jsonl")
    line = node_lines(jsonl)["reviewer"]
    if line["result"] != "inconclusive":
        pytest.fail(f"preparation: reviewer is not inconclusive: {line}")
    assert "reason" in line, line
    assert line["reason"] == reason
    assert "served_model" in line, line
    assert line["served_model"] is None
    assert MARKER not in jsonl


@pending
def test_A_I7_1_1_invalid_json_reason_in_jsonl(tmp_path: Path) -> None:
    assert_inconclusive_with_reason(tmp_path, NOT_JSON_FIXTURE, "invalid_json")


@pending
def test_A_I7_1_2_schema_mismatch_reason_in_jsonl(tmp_path: Path) -> None:
    assert_inconclusive_with_reason(tmp_path, OFF_SCHEMA_FIXTURE, "schema_mismatch")


@pending
def test_A_I7_1_3_reason_in_markdown_report(tmp_path: Path) -> None:
    report = read_text(review(tmp_path, NOT_JSON_FIXTURE) / "t.md")
    lines = report.split("\n")
    expected = "- reviewer: inconclusive (attempts: 2, reason: invalid_json)"
    assert expected in lines, report
    for ok_line in ("- security: ok (attempts: 1)", "- adversarial: ok (attempts: 1)"):
        assert ok_line in lines, report
    assert MARKER not in report


@pending
def test_A_I7_1_4_ok_node_has_null_reason(tmp_path: Path) -> None:
    lines = node_lines(read_text(review(tmp_path, APPROVE_FIXTURE) / "t.jsonl"))
    for node in NODES:
        line = lines[node]
        if line["result"] != "ok":
            pytest.fail(f"preparation: {node} is not ok: {line}")
        assert "reason" in line, line
        assert line["reason"] is None, line


def test_A_I7_1_5_stats_accepts_jsonl_without_the_new_keys(tmp_path: Path) -> None:
    """[guarda] The keys are removed, so the file stays "old" after the implementation."""
    reports = review(tmp_path, NOT_JSON_FIXTURE)
    stats = ["stats", "t", "--reports-dir", str(reports)]
    current = cli(stats)
    prep(current, "stats on the current telemetry")

    telemetry = reports / "t.jsonl"
    events = [json.loads(line) for line in read_text(telemetry).split("\n") if line]
    for event in events:
        event.pop("reason", None)
        event.pop("served_model", None)
    telemetry.write_bytes("".join(json.dumps(e) + "\n" for e in events).encode("utf-8"))

    old = cli(stats)
    assert old.returncode == 0, old.stderr
    assert old.stdout == current.stdout
    rows = [row.split("\t") for row in old.stdout.split("\n")[1:] if row]
    assert [(row[0], row[1], row[-1]) for row in rows] == [
        ("reviewer", "2", "inconclusive"),
        ("security", "1", "ok"),
        ("adversarial", "1", "ok"),
    ], old.stdout
