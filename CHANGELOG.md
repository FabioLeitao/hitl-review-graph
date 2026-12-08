# Changelog

Todas as mudanças notáveis deste projeto são documentadas aqui.

O formato segue o [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/),
e o projeto usa [Versionamento Semântico](https://semver.org/lang/pt-BR/).

## [Unreleased]

### Added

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

### Changed

- O checkpoint é aberto com a allowlist explícita do msgpack (`Diff` e `Finding`):
  o `resume` não emite mais o aviso de tipo não registrado e funciona com
  `LANGGRAPH_STRICT_MSGPACK=true`.
- `run` numa thread que já tem checkpoint e `resume` numa thread já decidida são
  recusados com saída 1.
- `review stats` lista só os eventos de nó.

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
