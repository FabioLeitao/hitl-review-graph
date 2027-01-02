"""Tests for the pure report renderer (docs/desenho/I4.md, item 7; I4.9)."""

from pathlib import Path

import pytest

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
    """Expected text recorded from write_report_node on `main` (383cf48), quickstart state.

    D-I5-22: only the evidence fence changed to its own line (I5.5, ADR-020).
    """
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
        "Evidence:\n```\n" + QUERY + "\n```\n\n"
        "## CRITICAL: Hardcoded secret key exposed\n"
        "File: src/auth.py:14\n"
        "Evidence:\n```\n" + SECRET + "\n```\n\n"
        "## MEDIUM: Function returns result without validation\n"
        "File: src/auth.py:17\n"
        "Evidence:\n```\nreturn execute_query(query)\n```\n\n\n"
        "## Node status\n"
        "- reviewer: ok (attempts: 1)\n"
        "- security: ok (attempts: 1)\n"
        "- adversarial: ok (attempts: 1)"
    )


# ---------------------------------------------------------------- I5.5 (ADR-020)


def _fenced_diff(evidence: str) -> Diff:
    """A diff whose added lines are exactly the evidence, so the finding is grounded."""
    lines = evidence.split("\n")
    body = "".join(f"+{line}\n" for line in lines)
    return Diff(
        f"diff --git a/x.py b/x.py\n--- a/x.py\n+++ b/x.py\n@@ -0,0 +1,{len(lines)} @@\n" + body
    )


def _entry(evidence: str) -> str:
    finding = Finding(file="x.py", line=1, severity="high", claim="c", evidence=evidence)
    text = render_report([finding], _fenced_diff(evidence), {}, {})
    assert "## HIGH: c\n" in text, "preparação: o achado não ficou ancorado"
    return text


def test_D_I5_19_fence_on_its_own_line():
    text = render_report([_f(14, "critical", "A")], DIFF, DECISIONS, METRICS)

    assert f"File: src/auth.py:14\nEvidence:\n```\n{SECRET}\n```\n" in text


BACKTICK_RUNS = (1, 2, 3, 4, 6)


def _with_run(k: int) -> str:
    return f"a {'`' * k} b"


@pytest.mark.parametrize("k", BACKTICK_RUNS)
def test_D_I5_20_fence_is_longer_than_the_longest_backtick_run(k: int):
    evidence = _with_run(k)
    fence = "`" * max(3, k + 1)

    lines = _entry(evidence).split("\n")

    assert "Evidence:" in lines, "\n".join(lines)
    i = lines.index("Evidence:")
    assert lines[i + 1] == fence
    assert lines[i + 2] == evidence
    assert lines[i + 3] == fence


def _fenced_body(text: str) -> str:
    """Text between the `Evidence:` + opening fence and the first line made only of
    at least as many backticks as the fence."""
    lines = text.split("\n")
    assert "Evidence:" in lines, "\n".join(lines)
    i = lines.index("Evidence:")
    fence = lines[i + 1]
    assert fence and set(fence) == {"`"} and len(fence) >= 3, fence
    body = []
    for line in lines[i + 2 :]:
        if line and set(line) == {"`"} and len(line) >= len(fence):
            return "\n".join(body)
        body.append(line)
    raise AssertionError("fence never closed")


@pytest.mark.parametrize(
    "evidence",
    [_with_run(k) for k in BACKTICK_RUNS]
    + ["```\ninside\n````", "x = 1\n``\n" + "`" * 6 + "\ny = 2"],
)
def test_D_I5_21_no_evidence_line_closes_the_fence(evidence: str):
    assert _fenced_body(_entry(evidence)) == evidence


# ---------------------------------------------------------------- I6.4 (ADR-025)

NEWLINES = pytest.mark.parametrize("newline", ["\n", "\r\n", "\r"], ids=["lf", "crlf", "cr"])


def _title_lines(text: str) -> list[str]:
    return [line for line in text.split("\n") if line.startswith("#")]


def _assert_one_title(newline: str) -> None:
    text = render_report([_f(14, "critical", f"a{newline}# Header")], DIFF, {}, {})

    assert _title_lines(text) == ["# Code Review Report", "## CRITICAL: a # Header"]
    assert "\r" not in text


def test_D_I6_11_newline_in_claim_becomes_a_space():
    _assert_one_title("\n")


@pytest.mark.parametrize("newline", ["\r\n", "\r"], ids=["crlf", "cr"])
def test_D_I6_12_crlf_and_cr_in_claim_become_a_space(newline: str):
    _assert_one_title(newline)


def test_D_I6_13_carriage_return_in_file_becomes_a_space():
    # Only "\r" can reach here: the Diff splits on "\n", so such a file is never grounded.
    diff = Diff(
        "diff --git a/x\r# Header b/x\r# Header\n--- a/x\r# Header\n+++ b/x\r# Header\n"
        "@@ -0,0 +1,1 @@\n+value = 1\n"
    )
    finding = Finding(file="x\r# Header", line=1, severity="high", claim="c", evidence="value = 1")

    text = render_report([finding], diff, {}, {})

    assert "## HIGH: c\n" in text, "preparação: o achado não ficou ancorado"
    assert "\nFile: x # Header:1\n" in text
    assert "\r" not in text


def test_D_I6_14_without_newlines_claim_and_file_are_unchanged():
    claim = "uses # and  two spaces \u2028 kept "

    text = render_report([_f(14, "critical", claim)], DIFF, {}, {})

    assert f"## CRITICAL: {claim}\nFile: src/auth.py:14\n" in text


def test_D_I6_14_without_newlines_file_with_hash_is_unchanged():
    name = "src/a  # b.py"
    diff = Diff(
        f"diff --git a/{name} b/{name}\n--- a/{name}\n+++ b/{name}\n@@ -0,0 +1,1 @@\n+value = 1\n"
    )
    finding = Finding(file=name, line=1, severity="high", claim="c", evidence="value = 1")

    text = render_report([finding], diff, {}, {})

    assert "## HIGH: c\n" in text, "preparação: o achado não ficou ancorado"
    assert f"\nFile: {name}:1\n" in text


def test_D_I7_1_6_report_node_status_shows_only_present_details() -> None:
    from review_graph.report import render_report
    from review_graph.state import Diff

    text = render_report(
        [],
        Diff(content=""),
        {"reviewer": "inconclusive", "security": "inconclusive", "adversarial": "ok"},
        {
            "reviewer": {"attempts": 2, "reason": "invalid_json", "served_model": "m-1"},
            "security": {"attempts": 2, "reason": "http_error"},
            "adversarial": {"attempts": 1},
        },
    )
    assert "- reviewer: inconclusive (attempts: 2, reason: invalid_json, model: m-1)" in text
    assert "- security: inconclusive (attempts: 2, reason: http_error)" in text
    assert "- adversarial: ok (attempts: 1)" in text


def test_D_I7_1_6_ok_node_shows_served_model_without_reason() -> None:
    from review_graph.report import render_report
    from review_graph.state import Diff

    text = render_report(
        [],
        Diff(content=""),
        {"reviewer": "ok"},
        {"reviewer": {"attempts": 1, "reason": None, "served_model": "m-1"}},
    )
    assert "- reviewer: ok (attempts: 1, model: m-1)" in text
