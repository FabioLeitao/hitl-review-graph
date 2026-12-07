# hitl-review-graph

A LangGraph-based code review system with multi-role reviewers and a human approval gate.

**Português (Brasil):** [README.pt_BR.md](README.pt_BR.md)

## What it is

This system executes a review graph using LangGraph. The graph loads a diff, runs three reviewer nodes (reviewer, security, adversarial) that call an injectable model provider, and stops at a human approval gate (`human_gate`). When the operator approves, the `write_report` node emits a grounded report that only includes findings whose evidence exists verbatim in the diff.

## Diagram

```mermaid
flowchart TD
    START --> load_diff
    load_diff --> reviewer
    reviewer --> security
    security --> adversarial
    adversarial --> human_gate
    human_gate -->|approve| write_report
    human_gate -->|reject| END
    write_report --> END
```

Nodes:
- `load_diff` – loads the diff into state
- `reviewer` – first reviewer node (code issues)
- `security` – security-focused reviewer node
- `adversarial` – adversarial reviewer node (tries to break the code)
- `human_gate` – interrupts and waits for human approval or rejection
- `write_report` – writes the final grounded report

## How to run

```bash
uv sync
uv run pytest -q
```

### Quickstart with fake provider

```bash
# Run the review (stops at human_gate)
uv run review run examples/vulnerable.diff --thread demo1 --model fake://tests/acceptance_data/fake_model_approve.json

# Approve the review
uv run review resume demo1 --approve --model fake://tests/acceptance_data/fake_model_approve.json

# View stats
uv run review stats demo1
```

Flags:
- `review run` requires `diff` (positional) and `--thread`; optional `--checkpoint-dir`, `--reports-dir`, `--model`
- `review resume` requires `thread` (positional) and either `--approve` or `--reject`; optional `--checkpoint-dir`, `--reports-dir`, `--model`
- `review stats` requires `thread` (positional); optional `--checkpoint-dir`, `--reports-dir`

### Real provider (FreeLLMAPI)

The CLI accepts an optional `--model` flag to use a real model provider. The only implemented real provider is an OpenAI-compatible endpoint (FreeLLMAPI is the chosen gateway; it was not exercised for real).

**Environment variables required:**
- `REVIEW_BASE_URL` — Base URL of the OpenAI-compatible API (e.g., `http://<your-gateway-host>/v1`)
- `REVIEW_API_KEY` — API key for the provider
- `REVIEW_MODEL` — Model name (e.g., `gpt-4o-mini`)

**Usage:**
```bash
export REVIEW_BASE_URL=http://<your-gateway-host>/v1
export REVIEW_API_KEY=your-api-key
export REVIEW_MODEL=gpt-4o-mini
uv run review run examples/vulnerable.diff --thread demo1 --model openai://freellmapi
```

**Important:** Only the fake provider (`fake://...`) and a local fake HTTP endpoint have been verified in tests. The real FreeLLMAPI provider was **not** run against the actual service unless the opt-in smoke test is explicitly enabled with `REVIEW_API_KEY`, `REVIEW_REAL_PROVIDER_SMOKE=1`, and `REVIEW_SMOKE_MODEL_SPEC` environment variables set.

## Evaluation results

Measured:
- Test suite: **128 passed, 1 skipped** (from `uv run pytest -q`)
- Acceptance criteria covered by tests:
  - **A4-C1** MCP `read_diff_hunk` (4 tests): returns requested hunk; unknown file/line returns not-found without crash; invalid input rejected; offline run reaches `human_gate`
  - **A4-C2** `review stats` (5 tests): one row per node in graph order; invalid response shows two attempts inconclusive; threads isolated; no secret in stdout/JSONL; unknown thread exits 1 with short message
  - **A4-C3** Small items (8 tests): Pydantic direct dependency; run/resume behavior unchanged; empty evidence line is not a wildcard; exact multiline evidence kept; one-character or boundary difference dropped
  - **A4-C4** Real provider offline parts (5 tests): normal runs need no provider key; unknown provider fails closed; provider timeout counts as attempt; invalid JSON follows retry; raw text not in telemetry

**Not evaluated:** No evaluation with a real model was run. The opt-in smoke test requires explicit operator configuration and was not executed.

## Limitations

- Real provider not exercised; only fake provider and local fake HTTP endpoint verified.
- Evidence is matched literally (whitespace is significant) with a token-boundary rule, so "x = 1" no longer matches "x = 10". Residue: the rule does not treat "." as part of a number, so a fabricated "x = 1" still passes against "x = 1.5".
- Multi-line evidence: the first line must be the end of a diff line, middle lines must be equal, and the last line must be the start of a diff line; no whitespace stripping.
- MCP server is local and read-only; it exposes only `read_diff_hunk` over stdio; no filesystem access outside the synthetic diff.
- Thread ID validation rejects path traversal (`..`) and non-alphanumeric characters (allowed: A-Z, a-z, 0-9, `.`, `_`, `-`).
- `keep_grounded` drops findings whose evidence does not appear verbatim in the diff at the specified line.

## License

MIT License — Copyright (c) 2026 Fabio Tavares Leitao