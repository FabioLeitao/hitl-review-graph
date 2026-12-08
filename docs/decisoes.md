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

- **Data:** 2026-12-08 · **Status:** aceita, complementada pelas ADR-013 e ADR-014 · **Decidiu:** arquiteto-senior (desenho I3)
- **Contexto:** medido em 2026-12-08: um `resume --reject` depois de um `--approve` saía 0, e um `run` repetido na mesma thread duplicava as linhas do `stats`. Com o veredito no `.jsonl`, isso geraria evidência contraditória para o PA.
- **Decisão:**
  - `resume` numa thread que não está parada no `human_gate` sai 1 (`is not waiting at human_gate`), e `run` numa thread que já tem checkpoint sai 1 (`already exists`), sem escrever nada;
  - a checagem vem depois da carga do provedor e não cria a pasta nem o banco do checkpoint (protótipo de 2026-12-08: do contrário, o A4-C4-3 cai);
  - uma nova tentativa do mesmo SHA usa a thread `pr<n>-<sha8>.<k>`.
- **Consequências:** a thread é imutável depois da decisão. O comportamento antigo de rodar de novo deixa de existir. O protótipo mostrou que nenhum teste da suíte dependia dele.

## ADR-013: a evidência da decisão humana é recuperável

- **Data:** 2026-12-08 · **Status:** aceita · **Decidiu:** arquiteto-senior (desenho I4, item I4.1, a partir da S1 da revisão do PR #23)
- **Contexto:** o `resume` grava a decisão no checkpoint e só depois escreve o `.md` e o evento `human_decision`. Medido em 2026-12-08 no `main` `383cf48`: com a pasta de relatórios sem escrita, o `resume --approve` sai com `PermissionError` e traceback, a thread fica decidida sem evidência, e repetir o `resume` dá `is not waiting at human_gate`. O PA não tinha como distinguir "decidida com evidência" de "decidida sem evidência". No checkpoint de uma thread decidida estão `human_decision` e `report`, também medido.
- **Decisão:**
  - o checkpoint continua sendo o ponto onde a decisão se torna definitiva;
  - antes de tocar o checkpoint, o `run` e o `resume` conferem se a pasta de relatórios aceita escrita (`cannot write to reports dir`, saída 1, nada criado);
  - uma falha de escrita depois do checkpoint sai 1, sem traceback, com `cannot write evidence for thread <id>: …; repeat the same resume to record it`;
  - o checkpoint distingue `decided` (`next == ()` e `human_decision` preenchido) de `incomplete` (grafo interrompido no meio, medido em 2026-12-08). Só a `decided` se recupera;
  - o `resume` de uma thread `decided` sem evento `human_decision` válido **recupera** a evidência: reescreve o `.md` a partir do `report` do estado (no approve) e acrescenta o evento com o `--by`/`--sha` da chamada e o `ts` de agora. Isso só acontece se a flag for igual à decisão gravada; se não for, sai 1 com `was decided as <d>`;
  - o `.md` é escrito por temporário e `os.replace`. Antes do evento, uma linha cortada no fim do `.jsonl` ganha um `\n`;
  - no `run`, a falha de escrita da telemetria depois do checkpoint sai 1 com `cannot write telemetry for thread <id>: …; use a new thread`, sem recuperação.
  
  Alternativa descartada: escrever a evidência antes de comprometer o checkpoint. Uma falha do checkpoint depois disso deixaria um veredito no `.jsonl` para uma thread ainda em `waiting`, e um `.md` de approve sem a decisão no estado.
- **Consequências:** a decisão continua sendo uma só (ADR-012). A recuperação nunca escolhe uma decisão nova, e o PA distingue a falha repetível (`cannot write evidence`) da terminal (`cannot write telemetry`) pelo prefixo. O `by` e o `sha` de um evento recuperado são os da chamada repetida. A frase "na saída 1 nada é escrito" ganha essas duas exceções nomeadas.

## ADR-014: a evidência também identifica a thread

- **Data:** 2026-12-08 · **Status:** aceita (complementa a ADR-012) · **Decidiu:** arquiteto-senior (desenho I4, item I4.6, a partir da S8 da revisão do PR #23)
- **Contexto:** a recusa da ADR-012 olhava só o `checkpoints.db`. Apagar o `--checkpoint-dir` e rodar a mesma thread de novo acrescentava um segundo ciclo ao `.jsonl` e deixava um `.md` de um approve antigo ao lado de um reject novo. É a evidência contraditória que a ADR-012 queria impedir, e ela acontece também com checkpoint efêmero e pasta de relatórios persistente. Medido em 2026-12-08: a própria suíte gravava em `~/.hitl-reports`, porque cinco testes não passavam `--reports-dir`.
- **Decisão:**
  - o `run` recusa (`already exists`) quando o checkpoint tem a thread **ou** quando já existe `<thread>.jsonl` ou `<thread>.md` na pasta de relatórios;
  - o `resume` recusa (`is not waiting at human_gate`) quando o `.jsonl` já tem um `human_decision` válido, mesmo com o checkpoint em `waiting`;
  - as checagens leem sem criar nada;
  - a suíte isola `HITL_REPORTS_DIR` e `HITL_CHECKPOINT_DIR` por teste (`tests/conftest.py`).
- **Consequências:** a thread fica imutável também do lado da evidência. Rodar de novo exige uma `--thread` nova (`pr<n>-<sha8>.<k>`); apagar pastas deixa de ser um caminho. Quem já tem `~/.hitl-reports/demo1.*` precisa usar outra thread no quickstart.

## ADR-015: um `file` fora do diff não vai à telemetria

- **Data:** 2026-12-08 · **Status:** aceita · **Decidiu:** arquiteto-senior (desenho I4, item I4.4, a partir da S4 da revisão do PR #23)
- **Contexto:** o `file` de um achado é texto livre do modelo (`min_length=1`). Nos descartados `file_not_in_diff` e em `mcp_tool_calls`, ele ia ao `.jsonl`, que nasce antes da decisão humana. Uma injeção de prompt no diff pode fazer o modelo pôr ali um trecho do diff ou um segredo, contra a ADR-010 e o "never" do README.
- **Decisão:**
  - uma função só, `file_for_telemetry`, decide: o `file` vai ao `.jsonl` só se for um arquivo do diff; senão, vai `file: null` com `file_len`;
  - o `FindingModel` não ganha `max_length`, porque uma resposta inteira do modelo se tornaria inválida por causa de um campo;
  - o `schema` continua `1`: a mudança só tira de um campo valores que eram vazamento, e o contrato do PA saiu na I3, mesclada no mesmo dia. Se o PA depender de `file` não nulo, isso vira `schema` 2 (pergunta 3 do desenho I4).
- **Consequências:** os nomes de arquivo do `.jsonl` passam a ser sempre caminhos do diff. Para ver o `file` inventado pelo modelo, é preciso rodar de novo.

## ADR-016: o relatório é uma função pura, compartilhada pelo gate e pelo approve

- **Data:** 2026-12-08 · **Status:** aceita · **Decidiu:** arquiteto-senior (desenho I4, itens I4.9 e I4.10)
- **Contexto:** o relatório só existia depois do approve (`write_report_node`), e o humano aprovava sem ver os achados, só as contagens do `run`. Na rodada real E-I3-1, o `.md` repetiu o mesmo achado 3 vezes, uma por nó.
- **Decisão:**
  - `render_report(findings, diff, decisions, metrics)` num módulo novo, `report.py`, que só importa `state`;
  - o relatório deduplica por `(file, line, evidence)`, com a linha re-ancorada, e mostra a maior severidade, o primeiro claim dessa severidade e `Reported: <n> times`;
  - o `write_report_node` e o comando novo `review show <id>` usam a mesma função. O `show` só lê o checkpoint e troca os caracteres de controle por `\xNN` antes de imprimir;
  - o stdout do `run` não muda.
- **Consequências:** o que o humano vê no gate é, byte a byte, o que o approve grava (sem caracteres de controle). A telemetria por nó (`kept`) continua contando as repetições; só o `.md` deduplica.
