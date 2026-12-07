# hitl-review-graph

Um sistema de revisão de código baseado em LangGraph com revisores multi-papel e um portão de aprovação humana.

**English:** [README.md](README.md)

## O que é

Este sistema executa um grafo de revisão usando LangGraph. O grafo carrega um diff, executa três nós revisores (reviewer, security, adversarial) que chamam um provedor de modelo injetável, e para em um portão de aprovação humana (`human_gate`). Quando o operador aprova, o nó `write_report` emite um relatório fundamentado que inclui apenas achados cuja evidência existe literalmente no diff.

## Diagrama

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

Nós:
- `load_diff` – carrega o diff no estado
- `reviewer` – primeiro nó revisor (problemas de código)
- `security` – nó revisor focado em segurança
- `adversarial` – nó revisor adversarial (tenta quebrar o código)
- `human_gate` – interrompe e aguarda aprovação ou rejeição humana
- `write_report` – escreve o relatório final fundamentado

## Como executar

```bash
uv sync
uv run pytest -q
```

### Início rápido com provedor falso

```bash
# Executa a revisão (para no human_gate)
uv run review run examples/vulnerable.diff --thread demo1 --model fake://tests/acceptance_data/fake_model_approve.json

# Aprova a revisão
uv run review resume demo1 --approve --model fake://tests/acceptance_data/fake_model_approve.json

# Ver estatísticas
uv run review stats demo1
```

Flags:
- `review run` exige `diff` (posicional) e `--thread`; opcional `--checkpoint-dir`, `--reports-dir`, `--model`
- `review resume` exige `thread` (posicional) e `--approve` ou `--reject`; opcional `--checkpoint-dir`, `--reports-dir`, `--model`
- `review stats` exige `thread` (posicional); opcional `--checkpoint-dir`, `--reports-dir`

### Provedor real (FreeLLMAPI)

O CLI aceita uma flag opcional `--model` para usar um provedor de modelo real. O único provedor real implementado é um endpoint compatível com OpenAI (o FreeLLMAPI é o gateway escolhido; não foi exercitado de verdade).

**Variáveis de ambiente necessárias:**
- `REVIEW_BASE_URL` — URL base da API compatível com OpenAI (ex.: `http://<seu-host-gateway>/v1`)
- `REVIEW_API_KEY` — Chave de API do provedor
- `REVIEW_MODEL` — Nome do modelo (ex.: `gpt-4o-mini`)

**Uso:**
```bash
export REVIEW_BASE_URL=http://<seu-host-gateway>/v1
export REVIEW_API_KEY=sua-chave-api
export REVIEW_MODEL=gpt-4o-mini
uv run review run examples/vulnerable.diff --thread demo1 --model openai://freellmapi
```

**Importante:** Apenas o provedor falso (`fake://...`) e um endpoint HTTP falso local foram verificados nos testes. O provedor FreeLLMAPI real **não** foi executado contra o serviço real a menos que o teste de fumaça opt-in seja explicitamente habilitado com as variáveis de ambiente `REVIEW_API_KEY`, `REVIEW_REAL_PROVIDER_SMOKE=1` e `REVIEW_SMOKE_MODEL_SPEC` definidas.

## Resultados de avaliação

Medidos:
- Suite de testes: **128 passed, 1 skipped** (de `uv run pytest -q`)
- Critérios de aceitação cobertos pelos testes:
  - **A4-C1** MCP `read_diff_hunk` (4 testes): retorna o hunk solicitado; arquivo/linha desconhecido retorna não-encontrado sem crash; entrada inválida rejeitada; execução offline chega ao `human_gate`
  - **A4-C2** `review stats` (5 testes): uma linha por nó na ordem do grafo; resposta inválida mostra duas tentativas inconclusiva; threads isolados; nenhum segredo no stdout/JSONL; thread desconhecida sai com código 1 e mensagem curta
  - **A4-C3** Itens pequenos (8 testes): dependência direta do Pydantic; comportamento run/resume inalterado; linha de evidência vazia não é curinga; evidência multilinha exata mantida; diferença de um caractere ou fronteira derrubada
  - **A4-C4** Partes offline do provedor real (5 testes): execuções normais não precisam de chave de provedor; provedor desconhecido falha fechado; timeout do provedor conta como tentativa; JSON inválido segue retry; texto bruto não vai para telemetria

**Não avaliado:** Nenhuma avaliação com modelo real foi executada. O teste de fumaça opt-in requer configuração explícita do operador e não foi rodado.

## Limitações

- Provedor real não exercitado; apenas provedor falso e endpoint HTTP falso local verificados.
- A evidência é comparada ao pé da letra (o espaço em branco conta), com uma regra de fronteira de token: "x = 1" não casa mais com "x = 10". Resíduo: a regra não trata "." como parte do número, então um "x = 1" inventado ainda passa contra "x = 1.5".
- Evidência de várias linhas: a primeira linha precisa ser o fim de uma linha do diff, as do meio iguais e a última o começo de uma linha do diff, sem remover espaços.
- Servidor MCP é local e somente leitura; expõe apenas `read_diff_hunk` via stdio; nenhum acesso ao sistema de arquivos fora do diff sintético.
- Validação de thread ID rejeita travessia de caminho (`..`) e caracteres não alfanuméricos (permitidos: A-Z, a-z, 0-9, `.`, `_`, `-`).
- `keep_grounded` descarta achados cuja evidência não aparece literalmente no diff na linha especificada.

## Licença

Licença MIT — Copyright (c) 2026 Fabio Tavares Leitao