"""Run the review graph over the planted-defect cases and print the measured result.

    uv run python eval/run.py --model openai://freellmapi [--repeat N] [--out DIR]

A defect counts as found when a finding that survived the grounding points to the expected
file and to one of the expected lines. That is a proxy: the claim text is not judged, and the
JSON output keeps every finding so a person can read them.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
from datetime import UTC, datetime
from pathlib import Path

from review_graph.cli import MODEL_NODES, run_command
from review_graph.model import Provider, load_provider

HERE = Path(__file__).resolve().parent


class Recorder:
    """Pass the calls through and keep the models the gateway says it served."""

    def __init__(self, provider: Provider) -> None:
        self.provider = provider
        self.served: set[str] = set()
        self.last_total_tokens: int | None = None

    def __call__(self, node: str, prompt: str) -> str:
        try:
            return self.provider(node, prompt)
        finally:
            self.last_total_tokens = getattr(self.provider, "last_total_tokens", None)
            if model := getattr(self.provider, "last_model", None):
                self.served.add(model)


def run_case(case: dict, model: Recorder, round_number: int) -> dict:
    """Run one case in throwaway dirs and score it."""
    model.served = set()
    with tempfile.TemporaryDirectory() as tmp:
        result = run_command(
            diff_path=str(HERE / "cases" / f"{case['name']}.diff"),
            thread_id="eval",
            checkpoint_dir=f"{tmp}/checkpoints",
            reports_dir=f"{tmp}/reports",
            model=model,
        )
    assert result is not None
    expected = case["expected"]
    findings = {
        (f.file, f.line, f.severity, f.claim, f.evidence): f for f in result["findings"]
    }.values()
    hits = [
        f
        for f in findings
        if expected and f.file == expected["file"] and f.line in expected["lines"]
    ]
    metrics = result["metrics"]
    return {
        "case": case["name"],
        "round": round_number,
        "planted": expected is not None,
        "found": bool(hits) if expected else None,
        "other_findings": len(findings) - len(hits),
        "dropped": sum(metrics[n]["dropped"] for n in MODEL_NODES),
        "inconclusive": [n for n in MODEL_NODES if result["decisions"][n] != "ok"],
        "latency_ms": sum(metrics[n]["latency_ms"] for n in MODEL_NODES),
        "tokens": sum(metrics[n]["tokens"] or 0 for n in MODEL_NODES),
        "served": sorted(model.served),
        "findings": [
            {"file": f.file, "line": f.line, "severity": f.severity, "claim": f.claim}
            for f in findings
        ],
    }


def summarize(rows: list[dict]) -> dict:
    """Totals. A case with an inconclusive node is never counted as a clean pass."""
    planted = [r for r in rows if r["planted"]]
    clean = [r for r in rows if not r["planted"]]
    return {
        "planted": len(planted),
        "found": sum(r["found"] for r in planted),
        "clean": len(clean),
        "clean_without_findings": sum(
            not r["other_findings"] and not r["inconclusive"] and not r["dropped"] for r in clean
        ),
        "inconclusive_nodes": sum(len(r["inconclusive"]) for r in rows),
        "nodes": len(rows) * len(MODEL_NODES),
    }


def markdown(report: dict) -> str:
    """The table to publish."""
    s = report["summary"]
    lines = [
        f"- Date: {report['date']}",
        f"- Requested model: `{report['requested_model']}`",
        f"- Served models: {', '.join(f'`{m}`' for m in report['served']) or 'not reported'}",
        f"- Planted defects found: {s['found']} of {s['planted']}",
        f"- Clean diffs without findings: {s['clean_without_findings']} of {s['clean']}",
        f"- Inconclusive nodes: {s['inconclusive_nodes']} of {s['nodes']}",
        "",
        "| Case | Round | Found | Other findings | Dropped | Inconclusive | Latency (ms) |",
        "|---|---|---|---|---|---|---|",
    ]
    for r in report["rows"]:
        found = {True: "yes", False: "no", None: "n/a"}[r["found"]]
        lines.append(
            f"| {r['case']} | {r['round']} | {found} | {r['other_findings']} | {r['dropped']} "
            f"| {', '.join(r['inconclusive']) or '-'} | {r['latency_ms']} |"
        )
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="eval/run.py", description=__doc__)
    parser.add_argument("--model", required=True, help="Model provider specification")
    parser.add_argument("--repeat", type=int, default=1, help="Rounds over every case")
    parser.add_argument("--out", type=Path, default=HERE / "results", help="Output directory")
    args = parser.parse_args(argv)
    if args.repeat < 1:
        parser.error("--repeat must be at least 1")
    try:
        model = Recorder(load_provider(args.model))
    except ValueError as exc:
        sys.stderr.write(f"eval: {exc}\n")
        return 1

    cases = json.loads((HERE / "cases.json").read_text(encoding="utf-8"))
    rows = []
    for round_number in range(1, args.repeat + 1):
        for case in cases:
            sys.stderr.write(f"round {round_number}: {case['name']}\n")
            rows.append(run_case(case, model, round_number))

    now = datetime.now(UTC)
    fake = args.model.startswith("fake://")
    report = {
        "date": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "requested_model": "fake" if fake else os.environ.get("REVIEW_MODEL", ""),
        "served": sorted({m for r in rows for m in r["served"]}),
        "summary": summarize(rows),
        "rows": rows,
    }
    args.out.mkdir(parents=True, exist_ok=True)
    base = args.out / now.strftime("%Y%m%dT%H%M%SZ")
    base.with_suffix(".json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    text = markdown(report)
    base.with_suffix(".md").write_text(text, encoding="utf-8")
    sys.stdout.write(text)
    # Every node failing means the provider is down, not that the review is bad.
    summary = report["summary"]
    return 1 if summary["inconclusive_nodes"] == summary["nodes"] else 0


if __name__ == "__main__":
    sys.exit(main())
