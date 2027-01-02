# Changelog

Todas as mudanças notáveis deste projeto são documentadas aqui.

O formato segue o [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/),
e o projeto usa [Versionamento Semântico](https://semver.org/lang/pt-BR/).

## [Unreleased]

### Added

- Nó `inconclusive` agora diz por quê: `reason` (categoria fechada, nunca o texto do erro) e
  `served_model` nas métricas, no `.jsonl` e no `.md` (I7.1, issue #72, ADR-030).
  Resposta inutilizável grava também `response_shape` e `response_len`, sem o texto.
- Timeouts configuráveis por ambiente: `REVIEW_MCP_TIMEOUT` (padrão 30 s, da subida do
  servidor até a resposta) e `REVIEW_API_TIMEOUT` (padrão 60 s). A ferramenta MCP
  normaliza o caminho com NFKC antes de validar, como defesa em profundidade (ADR-026).
- `eval/run.py`: avaliação com 5 defeitos plantados e 2 diffs limpos (ADR-029).
- `scripts/check_sdist.py`, no gate local e no CI: recusa no sdist arquivo fora do git (#18).
- Integração com o projectAgents como gate HITL opcional (tarefa I3, issue #19):
  convenção de thread `pr<n>-<sha8>`, contrato da CLI e das saídas documentado nos
  dois READMEs.
- Re-ancoragem da linha (G7): achado com evidência literal e linha errada por até 3
  é mantido na linha onde a evidência começa; empate e distância maior são
  descartados com motivo.
- Telemetria `schema` 1: eventos de nó com `reanchored`, `dropped_findings` (motivo,
  sem o texto da evidência), `mcp_tool_calls` por nó e `tokens` do provedor; evento
  `human_decision` no `resume`, com `--by` e `--sha` opcionais.
- `scripts/check-all.sh`, o gate local com as mesmas checagens do CI.
- Fixture `examples/fake_model_quickstart.json`, usada pelo início rápido.
- Rodada real E-I3-1 com o provedor FreeLLMAPI (2026-12-08, SHA `cd499c4`, modelo
  `poolside/laguna-xs-2.1` via auto, 10,5 s), registrada nos READMEs.
- `review show <id>`: imprime, sem mudar nada, o relatório que o approve vai gravar,
  com os caracteres de controle escapados como `\xNN` (épico I4, I4.10).
- Evidência recuperável (ADR-013): uma falha de escrita do `.md` ou do evento
  `human_decision` sai 1 com `cannot write evidence ...; repeat the same resume to
  record it`, e o mesmo `resume`, repetido, grava a evidência a partir do checkpoint
  (I4.1).
- `cannot write to checkpoint dir` e `cannot use checkpoint`: as duas pastas são
  conferidas antes de criar qualquer uma, e uma falha do SQLite sai 1, sem traceback
  e repetível (ADR-018, épico I5, I5.3).
- O `resume` recusa a thread parada no gate com telemetria incompleta: `thread <id>
  has incomplete telemetry; use a new thread` (ADR-021, I5.6).

### Changed

- O checkpoint é aberto com a allowlist explícita do msgpack (`Diff` e `Finding`):
  o `resume` não emite mais o aviso de tipo não registrado e funciona com
  `LANGGRAPH_STRICT_MSGPACK=true`.
- `run` numa thread que já tem checkpoint e `resume` numa thread já decidida são
  recusados com saída 1.
- `review stats` lista só os eventos de nó.
- A recusa da thread olha também `<thread>.jsonl` e `<thread>.md` no
  `--reports-dir` (ADR-014, I4.6).
- O diff é lido como UTF-8 estrito antes de criar qualquer pasta: arquivo ausente,
  pasta, texto que não é UTF-8 e arquivo ilegível saem 1, sem traceback e sem criar
  nada (I4.2, I4.7). A pasta de relatórios é conferida antes do checkpoint
  (`cannot write to reports dir`), e uma falha da telemetria no `run` sai com
  `cannot write telemetry ...; use a new thread` (I4.1).
- O `.md` lista cada achado uma vez, com `Reported: <n> times` quando vários nós o
  apontam (ADR-016, I4.9).
- Um `file` fora do diff vai ao `.jsonl` como `file: null` com `file_len`; o
  `schema` continua 1 (ADR-015, I4.4).
- `review stats` ignora as linhas que não são um objeto JSON e avisa quantas no
  stderr (I4.8).
- `Diff.anchor_lines` passa a ser linear no tamanho do arquivo, com o mesmo
  resultado (I4.3).
- A suíte de testes não escreve mais em `~/.hitl-reports` nem em
  `~/.hitl-checkpoints` (`tests/conftest.py`).
- O `.md` nasce com o modo do umask, como o `.jsonl`, e não mais `600` (ADR-017,
  I5.1).
- A evidência do `.md` fica entre cercas em linha própria, mais longas que qualquer
  sequência de crases dela; o `.md` com dois achados ou mais volta a ser Markdown
  válido (ADR-020, I5.5).
- O `show` escapa também os controles de bidi e os invisíveis, com `\uNNNN` acima de
  U+00FF (ADR-019, I5.4).
- O `show` escapa também o bloco de tags, as âncoras de anotação interlinear, U+180E,
  U+034F e os preenchedores Hangul, com `\UNNNNNNNN` acima de U+FFFF (ADR-024, I6.3).
- A recusa por telemetria incompleta cita o `--reports-dir` procurado (ADR-023, I6.1).
- Quebra de linha em `claim` ou `file` vira espaço no relatório (ADR-025, I6.4).
- Um symlink pendente como pasta de checkpoint ou de relatórios é recusado antes de
  criar qualquer coisa (ADR-022, I6.1).
- A thread de uso único remete à recuperação no README (I5.2).
- O `show` escapa todo caractere ignorável por padrão do Unicode, inclusive os seletores
  de variação (ADR-027, #61).
- A recusa por telemetria incompleta sugere repetir com o `--reports-dir` do `run` quando
  a pasta não tem evidência da thread (#64).
- O sdist leva só os arquivos do projeto, sem `.claude/` (#18).

### Fixed

- Uma linha adicionada que começa com `++ ` não é mais lida como cabeçalho de arquivo, o
  que descartava achados corretos (ADR-028).
- Um servidor MCP que trava ou não sobe não para mais o `run` (ADR-026, #8).
- `review stats` não cria o `--reports-dir` nem mostra um `Errno` cru (#65).
- Um spec de modelo que não pode ser interpretado é redigido por inteiro na telemetria (#8).
- Resposta do modelo envolta em cerca Markdown (```json ... ```) é aceita (strip_fence, #72).

## [0.1.0] - 2026-12-07

Primeira versão publicada. Funciona como demonstração de um grafo LangGraph de revisão
de mudanças de código com múltiplos revisores e um portão de aprovação humana. Não é
uma versão de produção.

### Added

- Pacote Python `review_graph` com estado tipado (`Finding`, `Diff`) e o filtro
  `keep_grounded`, que só aceita achados cuja evidência existe literalmente no diff
  (PR #1, PR #3).
- Grafo de revisão com os nós `load_diff`, `reviewer`, `security`, `adversarial`,
  `human_gate` e `write_report`. O grafo para no `human_gate` e espera aprovação ou
  rejeição humana (PR #6).
- Checkpoint em SQLite e comandos da CLI `review run` e `review resume` para continuar
  uma revisão pausada no portão humano (PR #6).
- Nós de modelo com duas tentativas por nó, validação de resposta com Pydantic e
  status `inconclusivo` quando as duas tentativas falham (PR #6).
- Opção `--model` com provedor falso (`fake://...`) para execuções offline e provedor
  compatível com OpenAI (`openai://`), usado com o FreeLLMAPI (PR #6).
- Cliente MCP em stdio para o servidor local `read_diff_hunk`, somente leitura e
  restrito ao diff sintético da execução (PR #6).
- Comando `review stats`, com uma linha por nó na ordem do grafo, saída em JSONL e
  sem segredos no stdout (PR #6).
- Pipeline de integração contínua com `pytest` e `ruff` em Python 3.12 e 3.13 (PR #1).
- Testes de aceitação de caixa-preta para o desenho da versão, incluindo os cenários
  de provedor, MCP e estatísticas (PR #6, PR #9, PR #12).
- Documentação de uso, avaliação e limitações em `README.md` e `README.pt_BR.md`
  (PR #6).

### Notas

- O provedor real (FreeLLMAPI) não foi exercitado contra o serviço real. Os testes
  verificam só o provedor falso e um endpoint HTTP falso local. O teste de fumaça com
  o provedor real é opt-in e exige configuração explícita do operador.
- As limitações da correspondência literal de evidências estão descritas no
  `README.md`.

[Unreleased]: https://github.com/FabioLeitao/hitl-review-graph/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/FabioLeitao/hitl-review-graph/releases/tag/v0.1.0
