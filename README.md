# hitl-review-graph

Small LangGraph and LangChain demo: multi-role code change review with grounded findings and human approval.

## Status

**Work in progress.** This is increment I1 of V1. The package skeleton, typed state (`Finding`, `Diff`), and the grounding filter `keep_grounded` are implemented with tests. The graph, MCP server, CLI, telemetry, and evaluation are not yet implemented.

## Quickstart (when ready)

```bash
uv sync
uv run review run examples/vulnerable.diff --thread demo1   # stops at human_gate
uv run review resume demo1 --approve                          # or --reject
uv run review stats demo1
uv run pytest -q
uv run ruff check . && uv run ruff format --check .
```

## Real provider (FreeLLMAPI)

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

## License

MIT License — Copyright (c) 2026 Fabio Tavares Leitao