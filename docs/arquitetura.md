# Arquitetura

Base que todo desenho e todo código do projeto seguem. Consolida, em 2026-12-08, o que o código e os PRs #6 a #20 já praticavam (ADR-008). As decisões ficam em `docs/decisoes.md`; os desenhos por tarefa, em `docs/desenho/`.

## Visão

`hitl-review-graph` é uma CLI e uma biblioteca Python locais (`review`), que revisam um diff com três nós de modelo e param num gate humano.

- **Grafo** (LangGraph): `load_diff → reviewer → security → adversarial → human_gate → write_report`. O `human_gate` interrompe o grafo, e o `resume` retoma pela thread.
- **Checkpoint:** SQLite em `<checkpoint-dir>/checkpoints.db`, com a allowlist explícita de tipos da ADR-011.
- **Provedores** (`model.py`): `fake://<fixture>`, determinístico, e `openai://`, compatível com OpenAI (FreeLLMAPI, ADR-007). Configuração só por ambiente (`REVIEW_BASE_URL`, `REVIEW_API_KEY`, `REVIEW_MODEL`, `REVIEW_API_TIMEOUT`).
- **MCP** (`mcp_server.py`): um servidor stdio local e só de leitura, com `read_diff_hunk` (ADR-003).
- **Saídas:**
  - `<reports-dir>/<thread>.md`: o relatório, só no approve;
  - `<reports-dir>/<thread>.jsonl`: a telemetria, schema 1 (ADR-010), e a fonte do `stats`.
- **Consumidor externo:** o projectAgents (PA), como gate HITL opcional, pela CLI e pelos arquivos de saída. O contrato está em `docs/desenho/I3.md` e nos READMEs.

## Camadas e dependências

| Módulo | Pode importar | Não pode importar |
|---|---|---|
| `state.py` (Finding, Diff, grounding G1–G7) | só a biblioteca padrão | nada do projeto |
| `model.py` (provedores) | biblioteca padrão | `graph`, `nodes`, `cli` |
| `nodes/common.py` (chamada ao modelo, teto, grounding no nó, MCP) | `state`, `model`, `pydantic`, `mcp` | `cli`, `graph` |
| `report.py` (o texto do relatório, com deduplicação; entra na I4, ADR-016) | `state` | `graph`, `nodes`, `cli`, `model` |
| `graph.py` (montagem do grafo, gate, relatório) | `state`, `report`, `nodes`, `langgraph` | `cli` |
| `cli.py` (argumentos, saver, telemetria, saídas, `show`) | todos os acima | — |
| `mcp_server.py` | biblioteca padrão, `mcp`, `state` (ADR-028) | `graph`, `nodes`, `cli` |

- O grounding (o que vale como evidência) mora só em `state.py`. Os nós e o relatório chamam `ground`/`keep_grounded` e nunca reimplementam regra.
- O saver do checkpoint é aberto num só ponto da CLI (ADR-011).
- O texto do relatório é gerado só por `report.render_report`, usado pelo approve e pelo `show` (ADR-016).
- Essas regras ainda não são conferidas por ferramenta; o `import-linter` está entre as ferramentas recomendadas (abaixo).

## Frontend

Não há. O projeto não tem telas.

## Convenções

- **Erros da CLI:** a mensagem vai ao stderr como `review: <mensagem>`, curta e sem traceback, com saída 1. A saída 2 é só do `argparse`. O `inconclusive` sai 0 (ADR-001).
- **Thread:** `^[A-Za-z0-9._-]+$`, sem `..`. A convenção do PA é `pr<n>-<sha8>[.<k>]`.
- **Data e hora:** UTC, `YYYY-MM-DDTHH:MM:SSZ`, sempre por um relógio injetável (parâmetro `now`), nunca lido direto no código testado.
- **Configuração:** pelo ambiente (`REVIEW_*` do provedor; `HITL_CHECKPOINT_DIR` e `HITL_REPORTS_DIR`), com as flags da CLI acima dele.
- **Segredos:** só no ambiente. Nunca aparecem em stdout, stderr, relatório, checkpoint ou telemetria (ADR-006). O spec do modelo é sempre redigido (`redact_model_spec`).
- **Telemetria:** JSONL só acrescentado, schema versionado. Não leva texto do diff, de prompt nem de resposta bruta (ADR-010).
- **Estado do grafo:** dado novo vai como tipo primitivo ou dict. Um dataclass novo entra na allowlist do checkpoint no mesmo commit (ADR-011).

## Padrões de teste

- **Unitários e de integração** são do dev, com TDD, em `tests/test_<módulo>.py`. Podem importar o pacote e injetar o provedor, o relógio e o servidor HTTP local.
- **Aceitação** é do QA, caixa-preta, em `tests/test_acceptance_<tarefa>.py`, com as fixtures em `tests/acceptance_data/`. O teste fala com o sistema só pela CLI em subprocesso (`uv run review …` ou `uv run python src/review_graph/cli.py …`), pelo stdout e o stderr, pelo código de saída e pelos arquivos de saída. Não importa `review_graph`.
- **Pendente:** `pytest.mark.xfail(strict=True, raises=AssertionError)`. Os passos de preparação de um teste pendente falham com `pytest.fail(...)` ou `RuntimeError`, nunca com `AssertionError`. Assim, uma preparação quebrada vira falha e não se passa por "falha esperada". O dev tira a marca ao implementar.
- **Comportamento que já existe no `main`** entra sem marca, como guarda do contrato, e o PR do QA declara quais (ADR-008). O desenho marca cada item como [novo] ou [guarda].
- **Determinismo:**
  - `tmp_path` por teste, com threads distintas;
  - sem rede externa. Um stub HTTP só em `127.0.0.1`, na porta 0, com `NO_PROXY=127.0.0.1,localhost` no ambiente do subprocesso;
  - o provedor `fake://` para tudo que não testa o próprio provedor;
  - o relógio sempre injetado;
  - sem `sleep`;
  - nenhum teste depende da ordem dos outros.
- **Provedor real:** só no teste opt-in (`REVIEW_REAL_PROVIDER_SMOKE=1` e a chave no ambiente), que pula sem eles. A rodada real de cada épico é evidência manual do operador, comentada na issue.
- **Mock:** pode simular o provedor e o relógio. Não pode simular o grounding, o checkpoint nem a CLI num teste de aceitação.

## Ferramentas

| Ferramenta | Para quê | Estado |
|---|---|---|
| `uv` | ambiente e lock (`uv sync --frozen`) | em uso |
| `ruff` (check e format) | lint e formato, `line-length` 100 | em uso, no CI |
| `pytest` (`--strict-markers --strict-config`) | testes | em uso, no CI (3.12 e 3.13) |
| `scripts/check-all.sh` | gate local, com as mesmas checagens do CI; imprime `CHECK_ALL_EXIT=<n>` | entra na I3 |
| `pyright` | tipos (config já no `pyproject.toml`) | recomendado; fora do gate até virar dependência de dev |
| `import-linter` | conferir a tabela de camadas | recomendado |
| `hypothesis` | casos de borda do grounding (G1–G7) | recomendado |
| `mutmut` | mutação nos módulos alterados, à mão | recomendado |

O projeto **não usa Docker**: é uma CLI local, e o `uv` isola o ambiente (ADR-008). Por isso não há `scripts/compose.sh`. Também não há gancho de commit: o gate é o `check-all.sh`, rodado antes do push e do PR.

## CI

GitHub Actions (`.github/workflows/ci.yml`): `test` em Python 3.12 e 3.13 (`uv sync --frozen` e `uv run pytest -q`) e `lint` (`ruff check` e `ruff format --check`), em PR e em push para o `main`. **Pendente:** ignorar, no push para o `main`, os commits só de `docs/**` e `.claude/agent-memory/**` (`paths-ignore`), pedido ao PM em 2026-12-08, na devolução da revisão da I3.

## TDD e merge

1. O QA abre o PR dos testes de aceitação antes, com os itens [novo] pendentes.
2. O dev faz primeiro um commit `test:`, com os testes `D` e os esqueletos do contrato (que levantam `NotImplementedError`), para os testes falharem pelo motivo certo.
3. Depois vêm os commits `feat:` e `fix:`, e por fim `refactor:`.
4. O que não cabe no TDD clássico (scripts, workflow) é testado como o desenho mandar. Por exemplo, o `check-all.sh` é testado com um `uv` falso no `PATH`.

O merge é sempre merge commit (`gh pr merge --merge`), nunca squash, para não perder a ordem dos commits.

— arquiteto-senior (harness claude-code, modelo anthropic:claude-opus-5-5)
