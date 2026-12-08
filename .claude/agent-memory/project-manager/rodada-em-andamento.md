---
name: rodada-em-andamento
description: Estado do hitl-review-graph após a rodada 4 (fechada em 2026-12-08) e os próximos passos
metadata:
  type: project
---

**Rodada 4 fechada (2026-12-08, US$ 70,48, evento #5 issuecomment-7534938247).** Mesclados: #20, #23 (I3, fecha #19; E-I3-1 real passou no cd499c4), #36, #38 (I4, fecha #25-#35), #46 (I4.12, fecha #37).

**Próximos passos (rodada 5):**
- PR #48 (testes I5, head b1c1981): pré-checagem "pronto para o revisor"; chamar a conferência do revisor (sonnet). Já houve 1 rodada de correção + 1 merge de conflito.
- Depois do #48: liberar o épico I5 (#40-#45, desenho docs/desenho/I5.md, risco alto, opus) ao backend-dev; I5.2 (#41) é trilha rápida dentro do mesmo PR.
- Novas sem desenho: I5.7 (#47), I4.13 (#50, trilha rápida, qa). Antigas: #18 (sdist), #8 (follow-ups).
- PRs de memória abertos para juntar num só: #21, #22, #24, #39, #49 e o branch memoria/revisores-rodada4 (sem PR). Branch remoto memoria/revisor-pr46 (da16bf4) mistura arquivos do QA: apagar só com o "sim" do operador (perguntado, sem resposta).
- Decisões do operador em aberto, seguindo pela suposição: I4 (show, dedup, schema 1, saída 1) e I5 (formato do .md, recusa por telemetria incompleta, umask do .md).

**Regras aprendidas nesta rodada:**
- Revisão de risco alto e PRs do QA: revisor-senior no opus, com fase cega antes (revisor-cego grava .claude/revisao-cega/pr<n>-<sha8>.md). docs/operacao.md corrigido por ordem do operador.
- Commit em clone compartilhado: sempre com pathspec; avisar isso aos agentes no pedido.
- Cyber deixa revisão PENDING na conta; ela bloqueia o gh pr review do revisor: submeter como COMMENT.

**Defeitos do framework a reportar:** ci_local.py não expande ${{ matrix.* }}; revisar-pr passo 9 commita sem pathspec; prechecagem.py:28 só pega caminhos como detalhe de máquina; hook pr-epic-guard ainda exige o "vai".

**Why:** retomar sem reler o histórico. **How to apply:** sessão nova começa pelo PR #48.
