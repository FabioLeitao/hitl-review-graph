# hitl-review-graph

Pequena demonstração de LangGraph e LangChain: revisão de mudança de código por múltiplos papéis com achados fundamentados e aprovação humana.

## Status

**Em andamento.** Este é o incremento I1 da V1. O esqueleto do pacote, os tipos de estado (`Finding`, `Diff`) e o filtro de fundamentação `keep_grounded` estão implementados com testes. O grafo, servidor MCP, CLI, telemetria e avaliação ainda não estão implementados.

## Início rápido (quando pronto)

```bash
uv sync
uv run review run examples/vulnerable.diff --thread demo1   # para no human_gate
uv run review resume demo1 --approve                          # ou --reject
uv run review stats demo1
uv run pytest -q
uv run ruff check . && uv run ruff format --check .
```

## Licença

Licença MIT — Copyright (c) 2026 Fabio Tavares Leitao