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

## ADR-017: o `.md` segue o umask

- **Data:** 2026-12-08 · **Status:** aceita · **Decidiu:** arquiteto-senior (desenho I5, item I5.1, a partir da S1 da revisão do PR #38)
- **Contexto:** desde a I4, o `.md` é escrito por um temporário e `os.replace` (ADR-013). O `NamedTemporaryFile` cria com `0600`, e o `os.replace` mantém esse modo. Medido em 2026-12-08: com umask `0022`, o `.md` saía `600` e o `.jsonl` `644`. Um consumidor com outro usuário ou grupo, num volume compartilhado, recebia `PermissionError`. Antes da I4, o `write_text` seguia o umask.
- **Decisão:**
  - o `.md` tem o modo `0o666 & ~umask`, igual ao do `.jsonl`, também na recuperação;
  - o temporário é criado com `os.open(..., O_WRONLY | O_CREAT | O_EXCL, 0o666)`, que aplica o umask sem mexer nele (medido: `644`, `660` e `600` com `0022`, `0007` e `0077`);
  - ler o umask com `os.umask(0)` e `os.umask(old)` fica proibido, porque o umask é do processo inteiro.
  
  Alternativa descartada: manter `600` de propósito, porque o `.md` traz o texto da evidência. A escolha de deixar o `.md` privado fica com quem roda, pelo umask (`077`).
- **Consequências:** o `.md` e o `.jsonl` têm o mesmo modo. Um `.md` com segredo do diff fica legível para quem o umask permitir (pergunta 3 do desenho I5).

## ADR-018: falhas do checkpoint SQLite sem traceback, e nada criado antes de as duas pastas servirem

- **Data:** 2026-12-08 · **Status:** aceita (complementa a ADR-013) · **Decidiu:** arquiteto-senior (desenho I5, item I5.3, a partir da F1 da revisão do PR #38)
- **Contexto:** `sqlite3.Error` não é `OSError`. Medido em 2026-12-08: um `checkpoints.db` inválido ou só de leitura fazia o `run`, o `resume` e o `show` saírem com traceback, e um `run` com a pasta do checkpoint inutilizável deixava a pasta de relatórios criada. O checkpoint está em WAL, e uma tentativa de escrita cria `-wal` e `-shm` com o modo do banco. Depois de consertados os três arquivos, o mesmo `resume` passa, porque a thread continua `waiting`.
- **Decisão:**
  - o `open_saver`, ponto único de abertura do checkpoint (ADR-011), converte todo `sqlite3.Error` (do `connect` e do corpo do `with`) em `ValueError("cannot use checkpoint <db>: <msg>")`. Nenhuma outra exceção é convertida;
  - antes de criar qualquer pasta, o `run_command` confere se a pasta de relatórios e a do checkpoint podem ser usadas (existe e aceita escrita, ou o ancestral existente mais próximo aceita). Senão, `cannot write to reports dir` ou `cannot write to checkpoint dir`, saída 1, nada criado.
- **Consequências:** o PA lê `cannot use checkpoint` como falha repetível, depois de consertado o banco. Os `-wal` e `-shm` que o SQLite cria ao lado de um banco existente ficam fora do "nada criado". Para root, a pré-checagem não vale, e a conversão continua cobrindo a falha.

## ADR-019: o `show` escapa os controles de bidi e os invisíveis

- **Data:** 2026-12-08 · **Status:** aceita (complementa a ADR-016) · **Decidiu:** arquiteto-senior (desenho I5, item I5.4, a partir da F2 da revisão do PR #38)
- **Contexto:** o escape do `show` cobria só C0, DEL e C1. Medido em 2026-12-08: U+202E, U+2028, U+200B, U+2066, U+FEFF e U+00AD passavam crus, o que permite um claim visualmente enganoso no terminal ("Trojan Source").
- **Decisão:**
  - a classe escapada é explícita: `[\x00-\x08\x0b-\x1f\x7f-\x9f­؜​-‏ -‮⁠-⁤⁦-⁩﻿]`;
  - até U+00FF, `\xNN`; acima, `\uNNNN`, com dígitos minúsculos;
  - sem `unicodedata`: a categoria depende da tabela Unicode do Python e mudaria o resultado entre 3.12 e 3.13;
  - o `.md` continua bruto.
- **Consequências:** um emoji com ZWJ aparece decomposto no `show`. Sem os caracteres da classe, o `show` continua igual ao `.md`, byte a byte.

## ADR-020: a cerca da evidência em linha própria, mais longa que as crases dela

- **Data:** 2026-12-08 · **Status:** aceita · **Decidiu:** arquiteto-senior (desenho I5, item I5.5, a partir da F3 da revisão do PR #38 e do achado LOW da cyber)
- **Contexto:** o `.md` escrevia `Evidence: ```` na mesma linha. Medido em 2026-12-08 com `markdown-it-py` (modo `commonmark`, ambiente efêmero): uma cerca precisa começar a linha, então a abertura não abria nada, e a linha de fechamento do primeiro achado abria um bloco que engolia o seguinte. Todo `.md` com dois achados ou mais já saía quebrado. Uma evidência com ```` ``` ```` também fechava a cerca antes da hora.
- **Decisão:**
  - `Evidence:` fica sozinha na linha, e a cerca vem na linha seguinte;
  - a cerca tem `max(3, k + 1)` crases, com `k` a maior sequência de crases da evidência;
  - o resto do formato não muda, e o `show` e o approve mudam juntos (ADR-016).
- **Consequências:** o formato do `.md` muda para todos os relatórios (pergunta 1 do desenho I5). Se o PA ler o `.md` por posição de linha, a alternativa é manter a linha e só alongar a cerca, que não conserta a leitura em Markdown.

## ADR-021: o `resume` recusa a thread com telemetria incompleta

- **Data:** 2026-12-08 · **Status:** aceita (complementa a ADR-013) · **Decidiu:** arquiteto-senior (desenho I5, item I5.6, a partir da F4 da revisão do PR #38)
- **Contexto:** a ADR-013 chama de terminal a thread de um `run` que falhou com `cannot write telemetry`, mas isso era só uma convenção. Medido em 2026-12-08: com linhas de nó faltando ou sem `.jsonl`, o `resume --approve` saía 0, e o PA que ignorasse a mensagem aprovava uma thread com telemetria incompleta. Um `run` sem `--model` para no gate sem `.jsonl` e com `metrics` vazio.
- **Decisão:**
  - numa thread `waiting`, o `resume` exige uma linha de nó válida (`event` igual a `node` ou ausente) para cada nó de `metrics` que está em `MODEL_NODES`. Senão, saída 1 com `thread <id> has incomplete telemetry; use a new thread`, sem escrever nada;
  - a checagem é só de leitura, vem depois da recusa por `incomplete` e por veredito e não vale para `decided` (a recuperação da ADR-013 não muda), nem para `show` e `stats`.
- **Consequências:** a thread de telemetria incompleta passa a ser terminal de fato, e o PA tem um prefixo novo para conhecer. Um `run` sem modelo continua aprovável. Protótipo de 2026-12-08: a suíte inteira passou com a recusa.

## ADR-022: `dir_usable` usa `os.path.lexists` para rejeitar symlink pendente

- **Data:** 2026-12-18 · **Status:** aceita (complementa a ADR-018) · **Decidiu:** arquiteto-senior (desenho I6, item I6.1a)
- **Contexto:** a função `dir_usable` (ADR-018) usava `candidate.exists()`, que retorna `False` para symlink pendente (o alvo não existe). Com isso, a checagem subia para o ancestral e retornava `True` se o ancestral tivesse escrita, permitindo que um `--checkpoint-dir` ou `--reports-dir` apontasse para um symlink pendente. O `mkdir` depois falhava, mas a pasta de relatórios já tinha sido criada.
- **Decisão:** trocar `candidate.exists()` por `os.path.lexists(candidate)`. Se `lexists` é `True` e `is_dir()` é `False` (symlink pendente ou arquivo), retorna `False`. A checagem do ancestral só acontece quando `lexists` é `False` (caminho não existe de todo).
- **Consequências:** um symlink pendente em `--checkpoint-dir` ou `--reports-dir` agora dá `cannot write to checkpoint dir` ou `cannot write to reports dir` antes de criar qualquer pasta. O comportamento para pastas reais e para caminhos inexistentes sob ancestral com escrita não muda.

## ADR-023: a recusa por telemetria incompleta cita o `--reports-dir`

- **Data:** 2026-12-18 · **Status:** aceita (complementa a ADR-021) · **Decidiu:** arquiteto-senior (desenho I6, item I6.1b)
- **Contexto:** um `resume` com outro `--reports-dir` era recusado sem dizer onde a telemetria foi procurada.
- **Decisão:** a mensagem ganha o sufixo ` (reports dir: <caminho>)`; o prefixo e as outras mensagens não mudam.
- **Consequências:** o operador vê o caminho tentado.

## ADR-024: classe de escape do `show` ampliada (tag block, interlinear annotation, mongolian vowel separator, CGJ, Hangul fillers)

- **Data:** 2026-12-18 · **Status:** aceita (complementa a ADR-019) · **Decidiu:** arquiteto-senior (desenho I6, item I6.3)
- **Contexto:** a ADR-019 (I5.4) define uma classe explícita de controles de bidi e invisíveis para o `show` escapar. A revisão automática de commit e a issue #52 apontaram que faltam: tag block U+E0000–U+E007F (fora do BMP, precisa escape `\U` de 8 dígitos), interlinear annotation anchors U+FFF9–U+FFFB, mongolian vowel separator U+180E, combining grapheme joiner U+034F e Hangul fillers U+115F, U+1160, U+3164, U+FFA0.
- **Decisão:** ampliar `SHOW_CONTROL_CHARS` com as faixas acima. Estender `_escape_char` para emitir `\UNNNNNNNN` (8 dígitos hex, minúsculos) quando `code > 0xFFFF`. A classe continua explícita, sem `unicodedata`, para 3.12 e 3.13 concordarem.
- **Consequências:** o `show` passa a escapar esses caracteres. Um emoji com ZWJ continua decomposto (o ZWJ U+200D já está na classe). O `.md` continua bruto (ADR-016). O formato `\U` é novo na saída do `show`.

## ADR-025: quebras de linha em claim e `file` viram espaço no relatório

- **Data:** 2026-12-18 · **Status:** aceita (complementa a ADR-016 e a ADR-020) · **Decidiu:** arquiteto-senior (desenho I6, item I6.4)
- **Contexto:** um claim ou `file` com quebra de linha podia criar título ou campo falso no `.md` (#47).
- **Decisão:** em `render_report`, `\r\n`, `\r` e `\n` de claim e `file` viram espaço. Como o `show` usa o mesmo `render_report`, vale para os dois.
- **Consequências:** a estrutura do relatório não depende do texto do modelo; o resto continua bruto.

## ADR-026: caminho do MCP normalizado com NFKC e prazos configuráveis

- **Data:** 2027-01-01 · **Status:** aceita · **Decidiu:** executor da PR #70, a pedido do operador. Saiu na PR #68 como "ADR-045", com número e pasta fora deste registro e com uma vulnerabilidade que não existia; este texto a substitui.
- **Contexto:** a ferramenta `read_diff_hunk` usa o `file` só como chave do índice do diff em memória e nunca abre esse caminho. Ela já recusava caminho absoluto e `..`, mas não as variantes Unicode. O prazo do MCP era fixo e cobria só a chamada: um servidor travado na subida parava o `run` para sempre.
- **Decisão:**
  - normalizar com NFKC antes da checagem, como defesa em profundidade;
  - `REVIEW_MCP_TIMEOUT` (padrão 30 s) cobre a subida, o handshake e a chamada; `REVIEW_API_TIMEOUT` (padrão 60 s) vale para o provedor;
  - qualquer falha do servidor MCP vira `"result": "error"` na telemetria, e o nó segue.
- **Consequências:** o NFKC não tira caracteres de largura zero: `.<U+200B>./x` passa na checagem e não acha nada. Se um dia a ferramenta abrir arquivos, a checagem tem de resolver o caminho e conferir a contenção. Um valor não numérico nas variáveis levanta `ValueError`.

## ADR-027: o `show` escapa todo caractere ignorável por padrão

- **Data:** 2027-01-01 · **Status:** aceita (completa a ADR-019 e a ADR-024) · **Decidiu:** executor da PR #70, a pedido do operador (#61)
- **Contexto:** a classe crescia por listas avulsas, e seletores de variação (que podem esconder dados num texto) passavam crus.
- **Decisão:** a classe passa a conter todo code point que o Unicode 16 lista como `Default_Ignorable_Code_Point`, mais os controles que já estavam nela. Continua explícita, sem `unicodedata`.
- **Consequências:** um emoji com U+FE0F aparece com `\ufe0f` no `show`. O `.md` continua bruto.

## ADR-028: o diff é lido pelas contagens do cabeçalho do trecho

- **Data:** 2027-01-01 · **Status:** aceita · **Decidiu:** executor da PR #70, a pedido do operador
- **Contexto:** medido em 2027-01-01: a linha adicionada `++ counter;` aparece no diff como `+++ counter;` e era lida como cabeçalho de arquivo. Os achados seguintes perdiam a âncora e eram descartados. O servidor MCP tinha uma segunda cópia do parser, com regra diferente de quebra de linha.
- **Decisão:** enquanto o trecho tem linhas a receber, pelas contagens do `@@`, toda linha é conteúdo. `diff --git` e `@@` sempre recomeçam. O `mcp_server.py` passa a usar o `Diff` de `state.py`.
- **Consequências:** um parser só. Um diff escrito à mão com contagem maior que o conteúdo só se recupera no próximo `diff --git` ou `@@`.

## ADR-029: avaliação com defeitos plantados

- **Data:** 2027-01-01 · **Status:** aceita · **Decidiu:** executor da PR #70, a pedido do operador (SPEC, "Testes")
- **Contexto:** a SPEC pede `eval/run.py` e pelo menos 5 diffs, com um limpo, e ele não existia.
- **Decisão:** 5 diffs com defeito e 2 limpos em `eval/`. Um defeito conta como achado quando um achado mantido aponta o arquivo e uma das linhas esperadas. Nó `inconclusive` ou achado descartado impede que um diff limpo conte como limpo. Todos os nós `inconclusive` dão saída 1.
- **Consequências:** a nota é aproximada, porque o texto do claim não é julgado; o JSON guarda os achados para leitura humana. A rodada real é do operador, porque agente não lê a chave do provedor.

## ADR-030: motivo do `inconclusive` em categoria fechada e modelo servido por nó

- **Data:** 2027-01-02 · **Status:** aceita · **Decidiu:** project-manager, no desenho I7.1 (#72)
- **Contexto:** o nó guardava `str(exc)` e o descartava; nem o `.jsonl` nem o `.md` diziam a causa. A mensagem do `ValidationError` ecoa a resposta do modelo, que pode conter o diff.
- **Decisão:** grava-se só a categoria (`reason`) e o `last_model` do provedor (`served_model`), sem controles e cortado em 200. Em `invalid_json` e `schema_mismatch`, grava-se ainda a forma (`response_shape`) e o tamanho (`response_len`) da resposta, sem o texto.
- **Consequências:** a causa é legível sem guardar a resposta crua. O `schema` do `.jsonl` continua 1.
