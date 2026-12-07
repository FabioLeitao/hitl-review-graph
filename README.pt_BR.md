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

## Provedor real (FreeLLMAPI)

O CLI aceita uma flag opcional `--model` para usar um provedor de modelo real. O único provedor real implementado é um endpoint compatível com OpenAI (o FreeLLMAPI é o gateway escolhido; não foi exercitado de verdade).

**Variáveis de ambiente necessárias:**
- `REVIEW_BASE_URL` — URL base da API compatível com OpenAI (ex.: `http://<host-do-gateway>/v1`)
- `REVIEW_API_KEY` — Chave de API do provedor
- `REVIEW_MODEL` — Nome do modelo (ex.: `gpt-4o-mini`)

**Uso:**
```bash
export REVIEW_BASE_URL=http://<host-do-gateway>/v1
export REVIEW_API_KEY=sua-chave-api
export REVIEW_MODEL=gpt-4o-mini
uv run review run examples/vulnerable.diff --thread demo1 --model openai://freellmapi
```

**Importante:** Apenas o provedor falso (`fake://...`) e um endpoint HTTP falso local foram verificados nos testes. O provedor FreeLLMAPI real **não** foi executado contra o serviço real a menos que o teste de fumaça opt-in seja explicitamente habilitado com as variáveis de ambiente `REVIEW_API_KEY`, `REVIEW_REAL_PROVIDER_SMOKE=1` e `REVIEW_SMOKE_MODEL_SPEC` definidas.

## Licença

Licença MIT — Copyright (c) 2026 Fabio Tavares Leitao