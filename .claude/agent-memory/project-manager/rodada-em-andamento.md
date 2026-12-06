---
name: rodada-em-andamento
description: Rodada do PM aberta em 2026-12-05 à noite (V1, issue #4); próximos passos e restrições
metadata:
  type: project
---

Rodada 1 aberta em 2026-12-05 (após 21:09), PM Claude Code Sonnet 5.5 effort low, a pedido do operador.

Pendente (2026-12-05): o modo automático barrou o comando que commitava esta memória e dava push no main; a memória está sem commit. Linha `Dev externo: opencode` já no main (1ef287b, escrita pelo operador). Push no main por mim segue sem permissão (não repetir). fila.py falha: não há docs/plano.md no main. Agora: delegar a #4 ao OpenCode em incrementos numa PR só; 1º /goal = grafo+interrupt+SQLite+CLI run/resume com teste sem rede entre processos; depois MCP, stats, README, linha vazia. Executor não toca tests/test_state.py (diff sem commit) nem .claude/; só `git add <caminho>`.

Usuário cobrou o QA (2026-12-05): depois do incremento 1 conferido e commitado, com o OpenCode parado, chamar qa-senior (caixa-preta pela issue #4 + spec) antes do merge. Painel w16:pP, agente oc-hitl; conferir examples/ e src/review_graph/tools.py (examples/ está fora da lista do brief).

Passos (contexto 322k, compactação não configurada): 1) branch feat/v1-graph de origin/main + ref backup/pre-i2-inc1; 2) briefing .md; 3) painel herdr + opencode TUI + /goal; 4) conferir, commitar como PM, pedir incremento 2. Desenho/QA separados dispensados nesta V1 (briefing do operador; issue #4 + SPEC são o desenho).

Estado lido: branch feat/v1-i2 em dia com o origin; `tests/test_state.py` modificado sem commit (+31 linhas, ainda passa, não prova a falha da linha vazia); só a issue #4 aberta; nenhum PR; docs/ tem só SPEC.pt_BR.md e operacao.md (sem plano.md); Modo autônomo; sem linha `Dev externo:`.

**Próximos passos:**
- Prioridade: issue #4 (I2) = grafo LangGraph com interrupt de aprovação humana, checkpoint SQLite, CLI run/resume, testes sem rede. Linha vazia depois.
- Pedir ao operador a linha `Dev externo:` em docs/operacao.md (só ele escreve) antes de delegar ao OpenCode (TUI em painel herdr, skills operar-dev-externo e operar-opencode, com /goal).

**Restrições:** branch no clone (sem worktree/cópia); sem squash/rebase/amend/force; sem draft; sem polling/sleep; máx. 2 tentativas; negar comando com crase ou $() em aspas duplas; se o executor repetir, parar e avisar; repo público: README honesto, sem citar outros repos, empresas ou candidaturas.

Estado (2026-12-05 ~22:50): desenho e testes de aceitação commitados localmente (329c8dd, branch feat/v1-graph, sem push). Dev externo PARADO: repetiu sondagens python -c e quis redefinir Finding em vez de importar de state.py. Código do dev sem commit; CLI não importa (graph.py ~118, Field). Aguardando decisão do usuário. Painel do dev aberto.

**Retomar por aqui (registro antes de clear/compact):**
- Desenho em docs/desenho/4.md e testes em tests/test_acceptance_issue4.py (commit 329c8dd, só local).
- Na árvore, sem commit: código do dev (graph, cli, tools, nodes, testes dele, examples/), pyproject/uv.lock com langgraph-checkpoint-sqlite, tests/test_state.py (não é do dev, não tocar).
- `src/review_graph/state.py` alterado pelo dev depois da retomada: trocou os campos `__checkpoint_*` por um `__post_init__` que não faz nada. Não aceitar assim.
- Decisão pendente: (1) fixar modelo mais forte no OpenCode (recomendado; o Auto falhou), (2) backend-dev-senior subagente, (3) Auto de novo.
- Pendente do operador: permissão de push no main (memória e custos sem push; branch local pm-memoria).
- Antes do merge: revisor-senior e conferência dos 7 critérios da #4.
- Ordem dos papéis: arquiteto, QA, dev. No OpenCode, conferir a persona antes de enviar.
