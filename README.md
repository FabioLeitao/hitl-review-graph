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

## License

MIT License — Copyright (c) 2026 Fabio Tavares Leitao