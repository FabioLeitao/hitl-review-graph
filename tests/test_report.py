"""Tests for the pure report renderer (docs/desenho/I4.md, item 7; I4.9)."""

from pathlib import Path

from review_graph.report import render_report
from review_graph.state import Diff, Finding

ROOT = Path(__file__).parent.parent
DIFF = Diff((ROOT / "examples" / "vulnerable.diff").read_text())
NODES = ("reviewer", "security", "adversarial")
DECISIONS: dict[str, str] = dict.fromkeys(NODES, "ok")
METRICS: dict[str, dict] = {n: {"attempts": 1} for n in NODES}
SECRET = 'secret_key = "sk-12345-hardcoded-secret"'
QUERY = "query = f\"SELECT * FROM users WHERE token = '{token}'\""


def _f(line: int, severity: str, claim: str, evidence: str = SECRET) -> Finding:
    return Finding(file="src/auth.py", line=line, severity=severity, claim=claim, evidence=evidence)  # type: ignore[arg-type]


def _after(lines: list[str], prefix: str) -> list[str]:
    return [lines[i + 1] for i, line in enumerate(lines) if line.startswith(prefix)]


def test_D_I4_24_duplicates_become_one_entry_with_highest_severity():
    findings = [_f(14, "high", "A"), _f(14, "critical", "B"), _f(14, "critical", "C")]

    lines = render_report(findings, DIFF, DECISIONS, METRICS).splitlines()

    assert [line for line in lines if line.startswith("## ") and ":" in line] == ["## CRITICAL: B"]
    assert [line for line in lines if line.startswith("File: ")] == ["File: src/auth.py:14"]
    assert _after(lines, "File: ") == ["Reported: 3 times"]


def test_D_I4_25_same_line_different_evidence_are_two_entries():
    findings = [
        _f(14, "high", "A", evidence="secret_key"),
        _f(14, "high", "B", evidence="sk-12345-hardcoded-secret"),
    ]

    text = render_report(findings, DIFF, DECISIONS, METRICS)

    assert text.count("File: src/auth.py:14") == 2
    assert "Reported:" not in text


def test_D_I4_26_key_uses_the_reanchored_line():
    findings = [_f(13, "high", "A"), _f(14, "medium", "B")]

    lines = render_report(findings, DIFF, DECISIONS, METRICS).splitlines()

    assert [line for line in lines if line.startswith("File: ")] == ["File: src/auth.py:14"]
    assert _after(lines, "File: ") == ["Reported: 2 times"]
    assert "## HIGH: A" in lines


def test_D_I4_27_without_duplicates_the_text_is_the_one_of_main():
    """Expected text recorded from write_report_node on `main` (383cf48), quickstart state."""
    findings = [
        _f(16, "high", "SQL injection via f-string", evidence=QUERY),
        _f(14, "critical", "Hardcoded secret key exposed"),
        _f(
            17,
            "medium",
            "Function returns result without validation",
            "return execute_query(query)",
        ),
    ]

    text = render_report(findings, DIFF, DECISIONS, METRICS)

    assert text == (
        "# Code Review Report\n\n"
        "## HIGH: SQL injection via f-string\n"
        "File: src/auth.py:16\n"
        "Evidence: ```\n" + QUERY + "\n```\n\n"
        "## CRITICAL: Hardcoded secret key exposed\n"
        "File: src/auth.py:14\n"
        "Evidence: ```\n" + SECRET + "\n```\n\n"
        "## MEDIUM: Function returns result without validation\n"
        "File: src/auth.py:17\n"
        "Evidence: ```\nreturn execute_query(query)\n```\n\n\n"
        "## Node status\n"
        "- reviewer: ok (attempts: 1)\n"
        "- security: ok (attempts: 1)\n"
        "- adversarial: ok (attempts: 1)"
    )
