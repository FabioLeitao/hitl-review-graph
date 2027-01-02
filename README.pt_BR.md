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

A primeira linha executa a revisão e para no `human_gate`; a segunda mostra o relatório que o approve vai gravar, para o humano vê-lo antes de decidir; a terceira aprova e grava o relatório (três achados, linhas 14, 16 e 17 de `src/auth.py`):

```bash
uv run review run examples/vulnerable.diff --thread demo1 --model fake://examples/fake_model_quickstart.json
uv run review show demo1
uv run review resume demo1 --approve --model fake://examples/fake_model_quickstart.json
```

Depois, veja as estatísticas por nó:

```bash
uv run review stats demo1
```

Uma thread é de uso único: o `run` numa thread que já tem checkpoint, ou cujo `<thread>.jsonl` ou `<thread>.md` já existe no `--reports-dir`, é recusado (`already exists`), e o `resume` numa thread já decidida, ou cujo `<thread>.jsonl` já tem um `human_decision`, também (`is not waiting at human_gate`), a não ser que a evidência dela falte (veja "cannot write evidence" abaixo). Para rodar o início rápido de novo, use uma `--thread` nova; apagar só o diretório de checkpoints não libera a thread, porque a evidência no `--reports-dir` (padrão `~/.hitl-reports`) continua a identificá-la.

Flags:
- `review run` exige `diff` (posicional) e `--thread`; opcional `--checkpoint-dir`, `--reports-dir`, `--model`
- `review resume` exige `thread` (posicional) e `--approve` ou `--reject`; opcional `--by`, `--sha`, `--checkpoint-dir`, `--reports-dir`, `--model`
- `review show` exige `thread` (posicional); opcional `--checkpoint-dir`
- `review stats` exige `thread` (posicional); opcional `--checkpoint-dir`, `--reports-dir`

### Provedor real (FreeLLMAPI)

O CLI aceita uma flag opcional `--model` para usar um provedor de modelo real. O único provedor real implementado é um endpoint compatível com OpenAI (o FreeLLMAPI é o gateway escolhido; foi exercitado na rodada real E-I3-1).

**Variáveis de ambiente necessárias:**
- `REVIEW_BASE_URL` — URL base da API compatível com OpenAI (ex.: `https://<seu-host-gateway>/v1`)
- `REVIEW_API_KEY` — Chave de API do provedor
- `REVIEW_MODEL` — Nome do modelo (ex.: `gpt-4o-mini`)

`http://` sem TLS só é aceito para `127.0.0.1` e `localhost`.

**Opcionais:** `REVIEW_API_TIMEOUT` (chamada ao provedor, padrão 60 segundos) e `REVIEW_MCP_TIMEOUT` (sessão MCP inteira de uma consulta, padrão 30 segundos).

**Uso:**
```bash
export REVIEW_BASE_URL=https://<seu-host-gateway>/v1
export REVIEW_API_KEY=sua-chave-api
export REVIEW_MODEL=gpt-4o-mini
uv run review run examples/vulnerable.diff --thread real1 --model openai://freellmapi
```

**Importante:** Apenas o provedor falso (`fake://...`) e um endpoint HTTP falso local foram verificados nos testes. O provedor FreeLLMAPI real foi exercitado na rodada real E-I3-1 (2026-12-08, SHA `cd499c4`, modelo `poolside/laguna-xs-2.1` via auto, 10,5 s). O teste de fumaça opt-in com `REVIEW_API_KEY`, `REVIEW_REAL_PROVIDER_SMOKE=1` e `REVIEW_SMOKE_MODEL_SPEC` continua disponível para execuções ad-hoc.

## Uso como gate HITL do projectAgents

O `hitl-review-graph` pode ser o gate humano opcional do projectAgents (PA). O PA fala com ele só pela CLI e pelos arquivos de saída abaixo.

**Convenção de thread.** Uma thread por commit revisado: `pr<n>-<sha8>`, em que `n` é o número do PR e `sha8` os 8 primeiros caracteres hexadecimais, minúsculos, do SHA do head (por exemplo `pr4-a1b2c3d4`). Nova tentativa do mesmo SHA: `pr<n>-<sha8>.<k>` (`k` = 2, 3, ...). A ferramenta só valida `^[A-Za-z0-9._-]+$` sem `..`; ela não lê o SHA do nome da thread.

**Comandos.**

```text
review run <diff> --thread <id> [--checkpoint-dir D] [--reports-dir R] [--model SPEC]
review resume <id> (--approve | --reject) [--by WHO] [--sha SHA] [--checkpoint-dir D] [--reports-dir R] [--model SPEC]
review show <id> [--checkpoint-dir D]
review stats <id> [--checkpoint-dir D] [--reports-dir R]
```

- `--by WHO`: quem decidiu, de 1 a 200 caracteres, sem caracteres de controle. Sem ele, o veredito grava `"by": null`.
- `--sha SHA`: o SHA completo do commit revisado, exatamente 40 caracteres hexadecimais minúsculos. Sem ele, `"sha": null`. Ele não é conferido contra o nome da thread nem contra o diff.
- O `run` imprime uma linha por nó, `<nó>: <ok|inconclusive> attempts=<n> kept=<k> dropped=<d>`, e depois `paused at human_gate: thread <id>`. O `resume` não imprime nada no stdout.
- O `show` lê o checkpoint, sem criar nem mudar nada, e imprime o relatório que o approve grava, seguido de uma quebra de linha. Os caracteres de controle (de U+0000 a U+001F, menos a quebra de linha e a tabulação, o U+007F e de U+0080 a U+009F), o hífen suave (U+00AD), a marca de letra árabe (U+061C), os de largura zero e as marcas de direção (U+200B a U+200F), os separadores de linha e de parágrafo e os embutidos de bidi (U+2028 a U+202E), os invisíveis (U+2060 a U+2064), os isolados de bidi (U+2066 a U+2069), o BOM (U+FEFF), o bloco de tags (U+E0000 a U+E007F), as âncoras de anotação interlinear (U+FFF9 a U+FFFB), o separador de vogal mongol (U+180E), o combining grapheme joiner (U+034F) os preenchedores Hangul (U+115F, U+1160, U+3164, U+FFA0), os seletores de variação e todo outro caractere que o Unicode lista como `Default_Ignorable_Code_Point` saem escapados: até U+00FF como `\xNN`, até U+FFFF como `\uNNNN`, acima como `\UNNNNNNNN` (hexadecimal minúsculo). No relatório (`show` e `.md`), uma quebra de linha no claim ou no nome do arquivo vira um espaço. Um emoji composto aparece decomposto, porque o ZWJ (U+200D) é escapado. Sem eles, a saída é o `.md` byte a byte, mais a quebra de linha. Numa thread interrompida entre nós, ele mostra só os nós que rodaram. O PA chama o `show` antes do `resume`; o stdout do `run` não muda.

**Códigos de saída.**

| Código | Quando |
|---|---|
| 0 | `run` parou no `human_gate`; `resume` concluiu (approve ou reject), inclusive numa recuperação (`review: evidence recovered for thread <id>` no stderr); `show` imprimiu o relatório; `stats` imprimiu a tabela |
| 1 | thread inválida; `review: diff file not found: <caminho>`; `review: diff is a directory: <caminho>`; `review: diff is not valid UTF-8: <caminho>`; `review: cannot read diff: <caminho>`; `review: cannot write to reports dir: <caminho>`; `review: cannot write to checkpoint dir: <caminho>`; `review: cannot use checkpoint <caminho do checkpoints.db>: <mensagem do sqlite>`; `review: cannot write evidence for thread <id>: <motivo>; repeat the same resume to record it`; `review: cannot write telemetry for thread <id>: <motivo>; use a new thread`; `review: thread <id> has incomplete telemetry; use a new thread (reports dir: <caminho>)`; `review: thread <id> was decided as <d>; repeat with --<d> to record the evidence`; provedor mal configurado ou fixture `fake://` inválida; `resume` sem flag ou com as duas; `--by` ou `--sha` inválido; `review: unknown thread: <id>`; `review: thread <id> already exists` (`run` numa thread que já tem checkpoint, `.jsonl` ou `.md`); `review: thread <id> is not waiting at human_gate` (`resume` numa thread já decidida ou interrompida, ou cujo `.jsonl` tem um `human_decision`); `review: no stats for thread <id>` |
| 2 | erro do `argparse` (argumento obrigatório faltando, opção ou subcomando desconhecido) |

Na saída 1, a mensagem vai ao stderr, sem traceback, e nada é escrito: nem checkpoint novo, nem linha no `.jsonl`, nem `.md`. As duas pastas são conferidas antes de criar qualquer uma, então um `run` recusado pela pasta do checkpoint não deixa a pasta de relatórios criada. Há quatro exceções nomeadas, que se distinguem pelo prefixo da mensagem:

- `cannot write evidence`: a decisão já é definitiva no checkpoint, mas o `.md` ou o evento `human_decision` não puderam ser gravados (disco cheio, permissão). É repetível: conserte o disco e rode o mesmo `resume` de novo; ele sai 0, grava o `.md` (no approve) a partir do checkpoint e acrescenta o evento com o `--by` e o `--sha` dessa chamada e a hora da recuperação. Um `resume` com a outra decisão é recusado (`was decided as <d>`). As threads decididas antes do schema 1 e sem `human_decision` são recuperadas do mesmo jeito.
- `cannot write telemetry`: o `run` chegou ao `human_gate`, mas os eventos de nó não puderam ser gravados. É terminal para a thread: use uma nova (`pr<n>-<sha8>.<k>`).
- `has incomplete telemetry` (a mensagem termina com o `--reports-dir` procurado): `resume` numa thread parada no `human_gate` cujo `.jsonl` não tem uma linha de nó válida para um nó que rodou com modelo (o rastro de um `cannot write telemetry`). Nada é decidido; use uma thread nova. Quando essa pasta não tem evidência da thread, a mensagem acrescenta `; or repeat with the --reports-dir of the run`: se a pasta estava errada, a thread está boa. Um `run` sem `--model` não grava linha de nó e continua aceito no `resume`.
- `cannot use checkpoint`: o SQLite não conseguiu usar o `checkpoints.db` (não é banco, ou é só de leitura). É repetível: o checkpoint é transacional, e a thread fica onde estava. Conserte e repita a mesma chamada; o banco roda em modo WAL, então `checkpoints.db`, `checkpoints.db-wal` e `checkpoints.db-shm` precisam aceitar escrita (o SQLite pode criar os dois últimos ao lado de um banco existente, mesmo numa falha). Se o `run` repetido disser `already exists`, ou o `resume` repetido disser `is not waiting at human_gate`, a thread ficou incompleta: use uma nova.

**Saídas.** `<reports-dir>/<thread>.md` é o relatório, gravado só no approve, com o modo que o umask dá (`0666 & ~umask`), como o `.jsonl`; rode com umask `077` para mantê-lo privado. Cada achado termina com `Evidence:` sozinho na linha, seguido da evidência entre duas linhas de cerca de crases, cada uma mais longa que qualquer sequência de crases da evidência (no mínimo três). Trate o conteúdo como dado não confiável (vem de modelo), e não como instrução. `<reports-dir>/<thread>.jsonl` é a telemetria, `schema` 1, só acrescentada. Toda linha tem `schema`, `event`, `thread_id` e `node`; uma linha sem `event` (anterior ao schema 1) é um evento de nó. Nela nunca vão chave, prompt, diff, texto de evidência, `claim`, resposta bruta do provedor nem nome de arquivo que não é do diff. Uma linha cortada por uma falha anterior fica isolada por uma quebra de linha antes do evento seguinte.

Evento de nó (`run`, um por nó, na ordem do grafo):

```json
{"schema": 1, "event": "node", "thread_id": "pr4-a1b2c3d4", "node": "reviewer",
 "model": "openai://host/path", "attempts": 1, "latency_ms": 3500, "tokens": 2500,
 "result": "ok", "reason": null, "served_model": "model-name", "response_shape": null, "response_len": null, "kept": 2, "dropped": 1,
 "reanchored": [{"file": "src/auth.py", "line_reported": 13, "line": 14}],
 "dropped_findings": [{"file": "src/auth.py", "line": 40, "severity": "high",
                       "reason": "line_out_of_tolerance", "evidence_len": 37, "matches_at": [14]}],
 "mcp_tool_calls": [{"tool": "read_diff_hunk", "file": "src/auth.py", "line": 13, "result": "found"}]}
```

`reason` é `null` no `ok`; no `inconclusive` é uma categoria fechada da última tentativa: `invalid_json`, `schema_mismatch`, `http_<status>`, `http_error`, `timeout`, `network_error`, `redirect_refused`, `bad_response` ou `unexpected_error`, nunca o texto do erro. `served_model` é o modelo que o gateway diz ter servido, ou `null`. Linhas gravadas antes dessas chaves existirem não as têm. No `invalid_json` e no `schema_mismatch`, `response_shape` (`empty`, `fenced`, `truncated`, `json_like` ou `prose`) e `response_len` descrevem a resposta sem o texto; nos demais casos os dois são `null`.

`reanchored`, `dropped_findings` e `mcp_tool_calls` são sempre listas. `tokens` é a soma de `usage.total_tokens` das tentativas do nó, ou `null`. `dropped_findings[].reason` é um destes: `file_not_in_diff`, `evidence_too_short`, `evidence_not_in_diff`, `line_out_of_tolerance`, `ambiguous_anchor`; `line` é a linha informada pelo modelo, e `matches_at`, as linhas onde a evidência casa. Quando o `file` informado pelo modelo não é um arquivo do diff, `dropped_findings[]` e `mcp_tool_calls[]` levam `"file": null` e `file_len` (o tamanho do nome) no lugar do nome; a presença de `file_len` indica que o `file` é nulo.

Evento de veredito (`resume`, um por `resume` concluído, depois do `.md` no approve):

```json
{"schema": 1, "event": "human_decision", "thread_id": "pr4-a1b2c3d4", "node": "human_gate",
 "decision": "approve", "by": "operador", "sha": "<40 hex ou null>", "ts": "2026-12-08T16:30:00Z"}
```

O `review stats` lista só os eventos de nó (colunas `node`, `attempts`, `latency_ms`, `tokens` e `result`, separadas por tabulação); a coluna `tokens` fica vazia quando é `null`. As linhas que não são um objeto JSON são ignoradas, com `review: ignored <n> invalid line(s) in <thread>.jsonl` no stderr.

**Relatório.** O `.md` lista cada achado mantido uma vez só: achados com o mesmo arquivo, a mesma linha (re-ancorada) e a mesma evidência, em geral apontados por mais de um nó, viram uma entrada, com a maior severidade, o `claim` do primeiro achado dessa severidade e uma linha `Reported: <n> times` logo depois de `File: <arquivo>:<linha>`.

**Grounding e re-ancoragem da linha (G7).** Um achado só é mantido se a evidência for um trecho literal do diff (G1 a G5). Os modelos costumam errar a linha por um, então a linha é re-ancorada: se a evidência começa na linha informada, o achado fica como está; senão, se ela começa numa única linha mais próxima, a até 3 linhas da informada, o achado fica com essa linha e aparece em `reanchored`. Empate entre duas linhas mais próximas é descartado (`ambiguous_anchor`), assim como o casamento mais próximo a mais de 3 linhas (`line_out_of_tolerance`). A re-ancoragem nunca aceita evidência que não está no diff.

**Fluxo de exemplo (PA).**

```bash
uv run review run pr.diff --thread pr4-a1b2c3d4 --model openai://freellmapi --reports-dir <dir>
uv run review show pr4-a1b2c3d4
uv run review resume pr4-a1b2c3d4 --approve --by operador --sha <sha completo> --reports-dir <dir>
uv run review stats pr4-a1b2c3d4 --reports-dir <dir>
```

**Antes de decidir.** O `run` sai 0 mesmo com um nó `inconclusive`. Nó inconclusivo ou relatório vazio não quer dizer que a mudança está boa: leia as linhas dos nós e o `show`. Com provedor real, o diff inteiro sai da máquina.

## Resultados de avaliação

### Defeitos plantados (`eval/run.py`)

Sete diffs sintéticos: cinco com um defeito plantado e dois limpos. O executor imprime uma tabela Markdown e a grava, com todos os achados, em `eval/results/` (fora do git):

```bash
uv run python eval/run.py --model openai://freellmapi --repeat 3
```

Um defeito conta como achado quando um achado ancorado aponta o arquivo e a linha esperados; o texto do claim não é julgado. **Nenhum resultado com modelo real foi medido ainda.**

### Testes e rodada real

Medidos:
- Suite de testes: **143 passed, 1 skipped** (de `uv run pytest`)
- Critérios de aceitação cobertos pelos testes:
  - **A4-C1** MCP `read_diff_hunk` (4 testes): retorna o hunk solicitado; arquivo/linha desconhecido retorna não-encontrado sem crash; entrada inválida rejeitada; execução offline chega ao `human_gate`
  - **A4-C2** `review stats` (5 testes): uma linha por nó na ordem do grafo; resposta inválida mostra duas tentativas inconclusiva; threads isolados; nenhum segredo no stdout/JSONL; thread desconhecida sai com código 1 e mensagem curta
  - **A4-C3** Itens pequenos (8 testes): dependência direta do Pydantic; comportamento run/resume inalterado; linha de evidência vazia não é curinga; evidência multilinha exata mantida; diferença de um caractere ou fronteira derrubada
  - **A4-C4** Partes offline do provedor real (5 testes): execuções normais não precisam de chave de provedor; provedor desconhecido falha fechado; timeout do provedor conta como tentativa; JSON inválido segue retry; texto bruto não vai para telemetria

### Rodada real (E-I3-1)

Uma rodada de avaliação real foi executada contra o gateway FreeLLMAPI de verdade em **2026-12-08**:

- **SHA sob teste:** `cd499c4`
- **Provedor:** FreeLLMAPI com `REVIEW_MODEL=auto`, que resolveu para `poolside/laguna-xs-2.1` (NVIDIA)
- **Tempo de execução:** 10,5 s
- **Achados:** Todos os 6 de 6 achados foram re-ancorados pelo G7 (2 por nó: segredo hardcoded linha real 14, injeção SQL linha real 16). O modelo reportou 12/14 (reviewer) e 13/15 (security, adversarial); linhas reais 14/16, dentro da tolerância 3. 0 descartados, nenhum `line_out_of_tolerance` nem `ambiguous_anchor`.
- **Decisão humana:** `approve` registrada no fluxo de eventos do `.jsonl`

Fonte: [comentário na issue #19 do GitHub](https://github.com/FabioLeitao/hitl-review-graph/issues/19#issuecomment-7529851379)

## Limitações

- O provedor FreeLLMAPI real foi exercitado uma vez (E-I3-1, 2026-12-08, SHA `cd499c4`); execuções de rotina usam o provedor falso e o endpoint HTTP falso local.
- A evidência é comparada ao pé da letra (o espaço em branco conta), com uma regra de fronteira de token: "x = 1" não casa mais com "x = 10". Resíduo: a regra não trata "." como parte do número, então um "x = 1" inventado ainda passa contra "x = 1.5".
- Evidência de várias linhas: a primeira linha precisa ser o fim de uma linha do diff, as do meio iguais e a última o começo de uma linha do diff, sem remover espaços.
- Servidor MCP é local e somente leitura; expõe apenas `read_diff_hunk` via stdio; nenhum acesso ao sistema de arquivos fora do diff sintético.
- Validação de thread ID rejeita travessia de caminho (`..`) e caracteres não alfanuméricos (permitidos: A-Z, a-z, 0-9, `.`, `_`, `-`).
- `keep_grounded` descarta achados cuja evidência não aparece literalmente no diff; uma linha informada errada por até 3 é re-ancorada na linha onde a evidência começa (G7).

## Licença

Licença MIT — Copyright (c) 2026 Fabio Tavares Leitao