---
name: rodada-em-andamento
description: Estado do hitl-review-graph após a rodada 4 (fechada em 2026-12-08) e os próximos passos
metadata:
  type: project
---

**Rodada 4 fechada (2026-12-08, US$ 70,48, evento #5 issuecomment-7534938247).** Mesclados: #20, #23 (I3, fecha #19; E-I3-1 real passou no cd499c4), #36, #38 (I4, fecha #25-#35), #46 (I4.12, fecha #37).

**Próximos passos (rodada 5):**
- PR #48 (testes I5) mesclado (262090a); memória do revisor juntada pelo #49 (#21, #22, #24, #39 resolvidos). Conferido no GitHub em 2026-12-18; não há PR aberto na lista.
- Liberar o épico I5 (#40-#45, desenho docs/desenho/I5.md, risco alto, opus) ao backend-dev; I5.2 (#41) é trilha rápida dentro do mesmo PR.
- Novas sem desenho: I5.7 (#47), I4.13 (#50, trilha rápida, qa). Antigas: #18 (sdist), #8 (follow-ups).
- Branch remoto memoria/revisor-pr46 (da16bf4) mistura arquivos do QA: apagar só com o "sim" do operador (perguntado, sem resposta).
- Decisões do operador em aberto, seguindo pela suposição: I4 (show, dedup, schema 1, saída 1) e I5 (formato do .md, recusa por telemetria incompleta, umask do .md).

**Regras aprendidas nesta rodada:**
- Revisão de risco alto e PRs do QA: revisor-senior no opus, com fase cega antes (revisor-cego grava .claude/revisao-cega/pr<n>-<sha8>.md). docs/operacao.md corrigido por ordem do operador.
- Commit em clone compartilhado: sempre com pathspec; avisar isso aos agentes no pedido.
- Cyber deixa revisão PENDING na conta; ela bloqueia o gh pr review do revisor: submeter como COMMENT.

**Defeitos do framework a reportar:** ci_local.py não expande ${{ matrix.* }}; revisar-pr passo 9 commita sem pathspec; prechecagem.py:28 só pega caminhos como detalhe de máquina; hook pr-epic-guard ainda exige o "vai".

**Why:** retomar sem reler o histórico. **How to apply:** sessão nova começa liberando o I5.

**Sessão 2026-12-18 (sem trabalho de código):** auditoria de prompts em `~/.claude`; os revisores não esperam mais teste com `sleep` nem commitam memória direto no `main` (levar ao repositório do framework). Em aberto com o operador: toda primeira revisão é em duas fases? (devs, QA, builder e documentador chamam o revisor-senior direto, sem o parecer cego).

**Rodada 5 (fechada 2026-12-18, US$ 15,97). Vale sobre os "próximos passos" acima:** I5 entregue no PR #53 (44911ca), revisado (ressalvas, sem bloqueante), CI verde, sugestões com destino (#55, #56; #52). Falta só `gh pr merge 53 --merge` (modo automático barrou: pedir ao usuário), depois evento `merge` nas #40-#45, mesclar o #54 (memória do revisor) e commitar a memória do revisor-cego (project_impl_prs.md, sem commit no clone). Fila sem `docs/plano.md`: o fila.py falha neste projeto.

**Pós-merge do I5 (2026-12-18):** o usuário mesclou o #53 (f39486c); #40-#45 fechadas, eventos `merge` registrados, memória do revisor-cego no main. Falta só o #54 (memória do revisor). Próximo: #55, #56, #52, #50, #47, #18, #8.

**Rodada 6 (início 2026-12-18 ~22h):** épico I6 (#55, #56, #52, #47), desenho em docs/desenho/I6.md (OpenCode + correções do PM); PR #58 de testes revisado (ressalvas, 0ddb3d9, cyber inconclusivo), falta mesclar #58 e #59 (memória do revisor). Depois: implementar I6 (dev, Risco padrão). Follow-ups: #57, #60.

**Rodada 6, atualização (2026-12-19):** I6 entregue e mesclado (#62), memória do revisor mesclada (#59, #63); o usuário fez os merges. Em curso: #60 + #50 (QA, trilha rápida, um PR). Depois: #57, #61, #64, #65, #18, #8; fechar a rodada com o custo. SSH porta 22 deu timeout: fetch/push por HTTPS com o credential helper do gh.

**Rodada 6 fechada (2026-12-19, US$ 18,25). Vale sobre o que está acima:** I6 mesclado (#62). Falta `gh pr merge 66 --merge` (#60, #50; ressalvas, cyber inconclusivo), depois evento `merge`. Follow-up novo #67 [I5.16]. Fila: #57, #61, #64, #65, #67, #18, #8.
