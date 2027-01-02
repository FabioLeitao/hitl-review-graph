# Modo de operação
Modo: autônomo
Desde: 2026-12-05
Decidido por: usuário
Paradas adiadas:
Lint: lint-here obrigatório antes da entrega (linha LINT_HERE_EXIT no PR, sem falha nova contra o main)
Proteção do main: não aplicada
Dev externo: opencode (correções de código; desenhos de risco baixo e padrão; primeira revisão consultiva de PR). Fica no Claude: todo o QA (qa-senior, testes, correções de testes, capturas e validação), veredito final de merge (revisor-senior: opus na primeira revisão de risco alto, padrão ou sem o campo e nos PRs do QA; sonnet nas conferências e no risco baixo, como manda a skill coordenar-fluxo; ordem do operador em 2026-12-08) e desenho de risco alto (arquiteto-senior). Ordem do operador em 2026-12-07: poupar tokens do Claude Code onde fizer sentido.

## Como usar personas e agentes no OpenCode (painel herdr)

- Painel do OpenCode: `herdr agent start <nome> --kind opencode --pane <id>`; nunca `opencode run` (headless proibido). Sem worktree: branch no clone.
- **Persona do papel:** `shift+tab` no painel troca o agente (Build, Plan e as personas em ordem alfabética). Confira no rodapé (ex.: `Qa-Senior · Auto`) antes de enviar. Papéis: arquiteto = `Arquiteto-Senior` (desenho), QA = `Qa-Senior` (testes de aceitação), dev = `Backend-Dev-Senior`/`Frontend-Dev-Senior`, revisão = `Revisor-Senior`.
- **Modelo:** Auto do FreeLLMAPI primeiro; fixar (ex.: Luna) só se o Auto falhar na tarefa, registrando o motivo. Troca por `/models`, filtro, Enter.
- **Missão:** `/goal` pelo seletor (digite `/goal`, confira que é a linha de cima, `Tab`), depois ` Read <brief.md> and reach that goal`, `Enter`. Rodapé deve mostrar `◎ goal`. Brief em arquivo, inglês, curto; uma tarefa por vez.
- **Skills:** a persona já carrega as suas fixas; no goal/steer vão só as específicas, cada `@skill` pelo seletor + `Tab` (texto colado sem Tab não carrega). Só as com `allow` em `~/.config/opencode/opencode.json`.
- **Steer:** o OpenCode aceita mensagem no meio do goal (`Enter`); mande cedo e curto. Se um seletor `@` estiver aberto, resolva com `Tab` antes do `Enter`, senão o texto fica na caixa. Diálogo de permissão aberto engole o texto: resolva primeiro.
- **Esperar sem polling:** `herdr agent wait`; ler a tela só ao fim ou quando bloquear.
- **Conferência do PM:** `git status`, `git diff --stat`, rodar `uv run pytest -q` e `lint-here` por conta própria; commit é do PM; o dev externo não faz commit nem push.

## Versões (ordem do operador, 2026-12-07)
- Preparação mecânica da versão (CHANGELOG, contagem nos READMEs, metadados do pyproject, `uv build` + `twine check`) vai ao OpenCode.
- A contagem de testes sai do log do CI do commit base; não se roda a suíte de novo para diff só de docs/metadados.
- O builder-senior fica com build, twine, tag assinada e Release.
Revisão HITL: hitl-review-graph
