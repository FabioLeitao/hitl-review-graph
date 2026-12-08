---
name: project-i3-integracao-pa
description: Estado da tarefa I3 (issue #19, épico da integração com o PA), branch tarefa/I3-integracao-pa, e o que ficou pendente
metadata:
  type: project
---

I3 (issue #19) entregue num PR só, branch `tarefa/I3-integracao-pa`, cobrindo o desenho revisado em c40e88d (passos 1 a 7 da sequência).

**Why:** ordem do operador: o épico inteiro num PR. Os passos 8 (rodada real E-I3-1) e 9 (resultado nos READMEs) são do operador, depois da revisão.

**How to apply:**
- Se o E-I3-1 passar, o passo 9 é só docs: trocar nos dois READMEs a frase "it was not exercised for real" (e a limitação "Real provider not exercised") pelo resultado (data, modelo, achados), rodar `scripts/check-all.sh` de novo e atualizar `CHECK_ALL_EXIT` no corpo do PR. Se falhar com `line_out_of_tolerance`, o PR volta ao arquiteto, sem afrouxar a G7.
- O repositório não tem o rótulo `em andamento`; o `gh issue edit --add-label` falha. Não criei o rótulo (é do PM).
- Escolha pequena: a recusa da ADR-012 mora em `run_command` (ValueError), e `thread_status` lê o estado pelo `get_state` sem criar pasta; `load_checkpoint` ficou exportado, mas a CLI não o usa mais.
