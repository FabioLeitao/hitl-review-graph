---
name: project-i3-integracao-pa
description: Lições da tarefa I3 (issue #19, épico da integração com o PA), branch tarefa/I3-integracao-pa
metadata:
  type: project
---

**Lições da I3 (issue #19):**

- O rótulo `em andamento` não existia no repositório; teve de ser criado pelo PM. O `gh issue edit --add-label` falha se o rótulo não existir.
- A recusa da ADR-012 (thread já existente) reside em `run_command` via `ValueError`; `thread_status` consulta o estado pelo `get_state` do LangGraph sem criar diretório. `load_checkpoint` permanece exportado, mas a CLI não o usa mais.
- O épico inteiro foi entregue num único PR (ordem do operador). A rodada real E-I3-1 e a atualização dos READMEs (passo 9) são execução do autor (dev), após a revisão.
