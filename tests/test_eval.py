"""The evaluation runner (eval/run.py), with the fake provider and no network."""

import importlib.util
import json
from pathlib import Path

import pytest

from review_graph.state import Diff

EVAL = Path(__file__).resolve().parent.parent / "eval"
CASES = json.loads((EVAL / "cases.json").read_text())

spec = importlib.util.spec_from_file_location("eval_run", EVAL / "run.py")
assert spec and spec.loader
eval_run = importlib.util.module_from_spec(spec)
spec.loader.exec_module(eval_run)


def _run(tmp_path: Path, responses: dict) -> tuple[int, dict]:
    fixture = tmp_path / "fake.json"
    fixture.write_text(json.dumps({"responses": responses}))
    code = eval_run.main(["--model", f"fake://{fixture}", "--out", str(tmp_path / "out")])
    return code, json.loads(next((tmp_path / "out").glob("*.json")).read_text())


def test_cases_cover_the_spec_and_expected_lines_exist():
    planted = [c for c in CASES if c["expected"]]
    assert len(planted) >= 4
    assert len(CASES) > len(planted)
    for case in CASES:
        diff = Diff((EVAL / "cases" / f"{case['name']}.diff").read_text())
        assert diff._file_hunks, case["name"]
        if case["expected"]:
            lines = {n for n, _ in diff._file_hunks[case["expected"]["file"]]}
            assert set(case["expected"]["lines"]) <= lines, case["name"]


def test_scores_a_found_defect_and_a_finding_elsewhere(tmp_path: Path):
    def finding(file, line, evidence):
        return {"file": file, "line": line, "severity": "high", "claim": "c", "evidence": evidence}

    found = finding("billing/pages.py", 3, "start = number * size")
    noise = finding("docs/usage.md", 5, "default output format")
    empty = {"findings": []}
    code, report = _run(
        tmp_path,
        {"reviewer": empty, "security": {"findings": [found, noise]}, "adversarial": empty},
    )
    rows = {r["case"]: r for r in report["rows"]}
    assert code == 0
    assert rows["off_by_one"]["found"] is True
    assert rows["sql_injection"]["found"] is False
    assert rows["clean_docs"]["other_findings"] == 1
    assert report["summary"]["found"] == 1
    assert report["summary"]["clean_without_findings"] == 0


def test_provider_down_is_a_failure_and_never_a_clean_pass(tmp_path: Path):
    bad = dict.fromkeys(("reviewer", "security", "adversarial"), "not json")
    code, report = _run(tmp_path, bad)
    assert code == 1
    assert report["summary"]["clean_without_findings"] == 0


@pytest.mark.parametrize("model", ["openai://x", "nope://x"])
def test_misconfigured_provider_exits_1(model, monkeypatch, capsys, tmp_path):
    monkeypatch.delenv("REVIEW_BASE_URL", raising=False)
    assert eval_run.main(["--model", model, "--out", str(tmp_path / "out")]) == 1
    assert capsys.readouterr().err.startswith("eval: ")
    assert not (tmp_path / "out").exists()
