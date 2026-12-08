# Decisões técnicas (ADR)

Registro das decisões técnicas do projeto. Cada uma tem número, título, data, status, contexto, decisão, consequências e quem decidiu. Uma decisão nova que muda outra não apaga a anterior: marca-a como "substituída por ADR-NNN".

As ADR-001 a ADR-007 são as decisões que estavam nos desenhos `docs/desenho/4.md` e `docs/desenho/4-c.md`, convertidas em 2026-12-08 sem mudar o conteúdo (só a forma).

---

## ADR-001: `inconclusive` não interrompe o run (saída 0, nunca 2)

- **Data:** 2026-12-06 · **Status:** aceita · **Decidiu:** arquiteto-senior (desenho 4, Decisão 1)
- **Contexto:** a SPEC diz que, depois de 2 tentativas, "o nó registra `inconclusive` e o grafo segue", e o critério 2 da #4 exige que a execução pare no `human_gate`.
- **Decisão:** um nó `inconclusive` não interrompe o run, que para no gate com saída 0.
- **Consequências:** sair com 2 encerraria o run antes do humano. Quem decide o que fazer com um nó inconclusivo é o humano no gate, e por isso ele aparece no stdout e no relatório.

## ADR-002: o provedor devolve texto e vive fora do estado

- **Data:** 2026-12-06 · **Status:** aceita · **Decidiu:** arquiteto-senior (desenho 4, Decisão 2)
- **Contexto:** os nós de modelo precisam de um provedor injetável e de um teto de tentativas.
- **Decisão:** o provedor fica preso por closure em `create_review_graph(model=...)`, fora do estado. O teto de 2 tentativas fica num só lugar (`call_node_model`) e `keep_grounded` roda no nó.
- **Consequências:** o humano nunca vê no gate um achado sem evidência. A ADR-010 acrescenta ao provedor um atributo opcional de tokens, sem mudar o tipo `Provider`.

## ADR-003: MCP local e só de leitura na V1

- **Data:** 2026-12-06 · **Status:** aceita · **Decidiu:** arquiteto-senior (desenho 4-c, Decision 1)
- **Decisão:** "MCP remains local and read-only for V1."
- **Consequências:** o critério 5 fica reproduzível offline, e o modelo não ganha acesso ao sistema de arquivos nem capacidade de mudar nada.

## ADR-004: o JSONL é a fonte do `stats`

- **Data:** 2026-12-06 · **Status:** aceita · **Decidiu:** arquiteto-senior (desenho 4-c, Decision 2)
- **Decisão:** "JSONL is the authoritative stats source."
- **Consequências:** o checkpoint guarda o estado do fluxo; a telemetria, só acrescentada, guarda os fatos de execução de cada nó. O formato passa ao schema 1 na ADR-010.

## ADR-005: a escolha do provedor real é do operador

- **Data:** 2026-12-06 · **Status:** aceita · **Decidiu:** arquiteto-senior (desenho 4-c, Decision 3)
- **Decisão:** "Real-provider choice belongs to the operator."
- **Consequências:** o desenho não escolhe fornecedor, não gera custo e não afirma verificação com modelo real.

## ADR-006: segredos só no ambiente, nunca na telemetria

- **Data:** 2026-12-06 · **Status:** aceita · **Decidiu:** arquiteto-senior (desenho 4-c, Decision 4)
- **Decisão:** "Secrets are environment-only and never telemetry data."
- **Consequências:** é uma fronteira de segurança, não uma conveniência. Nenhuma saída, relatório, checkpoint, evento JSONL ou exceção contém chave.

## ADR-007: FreeLLMAPI como provedor real

- **Data:** 2026-12-06 · **Status:** aceita · **Decidiu:** operador (no chat), registrado no desenho 4-c, Decision 5
- **Decisão:** o provedor real é o FreeLLMAPI, um gateway compatível com OpenAI. A ADR-005 continua valendo para qualquer outro fornecedor.
- **Consequências:** a escolha não muda o limite de verificação: o endpoint real só conta como medido depois do teste opt-in. A rodada real de 2026-12-08 (issue #19) foi a primeira medição.

## ADR-008: base da arquitetura (uv sem Docker, estrutura da aceitação, gate local)

- **Data:** 2026-12-08 · **Status:** aceita · **Decidiu:** arquiteto-senior, consolidando a prática dos PRs #6 a #20
- **Contexto:** não havia `docs/arquitetura.md`. As convenções viviam só nos PRs, e o QA e o revisor cego do PR #20 pediram que fossem registradas.
- **Decisão:** vale o `docs/arquitetura.md`. Em resumo:
  - o projeto roda com `uv`, sem Docker, porque é uma CLI e uma biblioteca locais;
  - os testes de aceitação ficam em `tests/test_acceptance_<tarefa>.py`, são caixa-preta, falam com a CLI por subprocesso e usam as fixtures de `tests/acceptance_data/`;
  - o teste pendente usa `xfail(strict=True, raises=AssertionError)`, e a falha de preparação nunca levanta `AssertionError`;
  - o teste de aceitação de um comportamento que já existe no `main` entra **sem marca**, como guarda do contrato, e o PR declara isso. Com `xfail(strict=True)`, ele daria XPASS e quebraria o CI;
  - o gate local é `scripts/check-all.sh` (criado na I3), e todo merge é merge commit.
- **Consequências:** o "vermelho antes da implementação" só vale para o que falta de fato. O desenho marca cada item como [novo] ou [guarda], para o QA saber qual leva marca.

## ADR-009: re-ancoragem da evidência (G7), com tolerância de 3 linhas

- **Data:** 2026-12-08 · **Status:** aceita · **Decidiu:** arquiteto-senior (desenho I3), por ordem do operador de operacionalizar a integração com o PA
- **Contexto:** na rodada real com o FreeLLMAPI, os 3 nós acharam as 2 vulnerabilidades com a evidência literal e correta, mas com a linha errada por 1. A G6 exigia a linha exata, e o gate descartou 6 de 6 achados corretos. A fixture do quickstart tinha o mesmo erro.
- **Decisão:**
  - G1 a G5 continuam decidindo se a evidência é literal;
  - a nova G7 move a âncora para a linha mais próxima, até 3 de distância, onde o trecho literal começa;
  - um empate entre duas linhas é descartado (`ambiguous_anchor`);
  - fora da tolerância, o achado é descartado (`line_out_of_tolerance`);
  - a G6 passa a valer para o achado mantido.
  
  Alternativas descartadas: corrigir a linha sem limite de distância, porque ancoraria em texto repetido longe da afirmação; e anotar os números de linha no prompt, porque depende do modelo e não é testável sem a chave (fica para depois da rodada real).
- **Consequências:**
  - evidência fabricada continua caindo;
  - o resíduo aceito é ancorar num vizinho com o mesmo texto, e quem julga a afirmação é o humano no gate;
  - o protótipo em 2026-12-08 passou a suíte inteira;
  - mudar a tolerância exige uma medição nova.

## ADR-010: telemetria JSONL schema 1

- **Data:** 2026-12-08 · **Status:** aceita · **Decidiu:** arquiteto-senior (desenho I3)
- **Contexto:** o PA consome o `.jsonl` como evidência, e faltavam dados nele: o veredito humano, os descartados e os tokens. Além disso, as `mcp_tool_calls` do `reviewer` vazavam para os outros nós.
- **Decisão:**
  - toda linha tem `schema`, `event`, `thread_id` e `node`;
  - os eventos são `node` e `human_decision` (este com `node: "human_gate"`, `decision`, `by`, `sha` opcional informado pelo PA e `ts` UTC);
  - os descartados vão com o motivo, a linha informada, `evidence_len` e `matches_at`, **sem** o texto da evidência nem o `claim`, porque o `.jsonl` nasce antes do veredito e a regra do 4-c proíbe trechos do diff na telemetria;
  - `tokens` é a soma de `usage.total_tokens` das tentativas, por um atributo opcional `last_total_tokens` do provedor;
  - o `stats` mostra só os eventos de nó;
  - uma linha antiga, sem `event`, é lida como evento de nó.
- **Consequências:** o diagnóstico da rodada real (linha informada contra a linha onde a evidência casa) sai do próprio `.jsonl`. O texto dos achados mantidos fica só no `.md`.

## ADR-011: allowlist explícita do msgpack no checkpoint

- **Data:** 2026-12-08 · **Status:** aceita · **Decidiu:** arquiteto-senior (desenho I3)
- **Contexto:** o LangGraph avisa que vai bloquear a desserialização de tipos não registrados (`review_graph.state.Diff`). Com `LANGGRAPH_STRICT_MSGPACK=true`, o `resume` já sai 0 com o relatório vazio, em silêncio. Isso foi medido em 2026-12-08 com langgraph-checkpoint 4.3.2.
- **Decisão:** o `SqliteSaver` é aberto num só ponto, com `JsonPlusSerializer(allowed_msgpack_modules=[("review_graph.state", "Diff"), ("review_graph.state", "Finding")])`. Todo tipo novo no estado do grafo entra nessa lista no mesmo commit. Dado novo, de preferência, vai no estado como dict simples.
- **Consequências:** o `resume` funciona com e sem o modo estrito. Um checkpoint adulterado com outro tipo é bloqueado.

## ADR-012: uma decisão humana por thread

- **Data:** 2026-12-08 · **Status:** aceita · **Decidiu:** arquiteto-senior (desenho I3)
- **Contexto:** medido em 2026-12-08: um `resume --reject` depois de um `--approve` saía 0, e um `run` repetido na mesma thread duplicava as linhas do `stats`. Com o veredito no `.jsonl`, isso geraria evidência contraditória para o PA.
- **Decisão:**
  - `resume` numa thread que não está parada no `human_gate` sai 1 (`is not waiting at human_gate`), e `run` numa thread que já tem checkpoint sai 1 (`already exists`), sem escrever nada;
  - a checagem vem depois da carga do provedor e não cria a pasta nem o banco do checkpoint (protótipo de 2026-12-08: do contrário, o A4-C4-3 cai);
  - uma nova tentativa do mesmo SHA usa a thread `pr<n>-<sha8>.<k>`.
- **Consequências:** a thread é imutável depois da decisão. O comportamento antigo de rodar de novo deixa de existir. O protótipo mostrou que nenhum teste da suíte dependia dele.
