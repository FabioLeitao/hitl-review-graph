---
name: project-release-prs
description: O que conferir em PR de release do hitl-review-graph (CHANGELOG, contagem de testes, READMEs, sdist, LINT_HERE_EXIT)
metadata:
  type: project
---

- Literais do CHANGELOG/README contra o código: status é `inconclusive` (inglês), não `inconclusivo`. Faça `git grep` de cada termo entre crases.
- Contagem de testes: o CI roda `pytest -q` com `addopts -q`, e o log não tem linha de resumo. Confira com `uv run pytest --collect-only -o addopts=""` mais os `skipif` e o `@pending`.
- As descrições A4-* dos READMEs ficam defasadas depois de revisões do desenho (R3 de `4.md`). Cruze com o desenho, não só a contagem.
- O sdist não tem `include`/`exclude`. O hatchling não respeita o `.gitignore` aninhado de `.claude/seguranca/`, então o build só é seguro a partir de checkout limpo.
- PR de docs/metadados também precisa da linha `LINT_HERE_EXIT` na descrição (`docs/operacao.md:6`). O builder já a esqueceu.

**Why:** visto na revisão cega do PR #14 (2026-12-08).
**How to apply:** em todo PR `release:` ou que mexa em CHANGELOG, READMEs ou `pyproject.toml`.
