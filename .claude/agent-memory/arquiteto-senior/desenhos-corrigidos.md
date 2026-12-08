---
name: desenhos-corrigidos
description: Desenhos que precisaram ser refeitos e por quê (I3 v1 especificava o que já existia no main)
metadata:
  type: project
---

- **I3 v1 (2026-12-08, escrito pelo opencode):** especificava quase só comportamento que já existia. O QA não teve vermelho para os testes (6 de 7 passavam no `main`), e o revisor cego apontou isso. A revisão do mesmo dia marcou cada item D e A como [novo] ou [guarda] e virou o épico da integração com o PA.
- **I3 v2, :174 (2026-12-08, revisão do PR #20):** a premissa "modo estrito: resume sai 0 com relatório vazio" foi medida com `fake_model_approve.json` contra `vulnerable.diff`, que dá `kept=0`. Com achado mantido, o resume sai 1 (Finding bloqueado vira dict). Premissa de checkpoint se mede com achado mantido E sem achado.

**Why:** um desenho sem vermelho quebra o TDD e a regra de pendentes (`xfail strict` dá XPASS).
**How to apply:** antes de gravar, rodar o comportamento no `main` (fake://, `uv run --frozen review …`) e marcar [novo]/[guarda]. Um desenho de risco alto fica com o arquiteto Claude (`docs/operacao.md`). Ver [[pontos-frageis]].
