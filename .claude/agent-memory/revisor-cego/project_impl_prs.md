---
name: project-impl-prs
description: O que conferir em PR de implementação do hitl-review-graph (épicos com passo do operador, estado gravado antes da evidência, vermelho do test:)
metadata:
  type: project
---

- Épico com passo manual do operador na "Sequência" do desenho (ex.: E-I3-1, rodada real) e `Closes #n` no corpo: no modo autônomo, "ressalvas" libera o merge antes do passo. Se o passo é do mesmo PR, é bloqueante de processo (ou trocar por `Refs`).
- Com a ADR-012 (thread de uso único), procure escrita de evidência (`.md`, `.jsonl`) **depois** de `graph.invoke` comprometer o checkpoint: `OSError` ali deixa a decisão irrecuperável, e o `main` da CLI só captura `ValueError`.
- "Nada é escrito na saída 1" (README/desenho): confira a ordem em `run_command`; `resolve_checkpoint_db` e `sqlite3.connect` vêm antes da leitura do diff.
- `ci_local.py --commit` não expande `${{ matrix.python-version }}` e acusa `.ruff_cache/` (saída 4): o vermelho do `test:` sai por leitura dos esqueletos (`NotImplementedError`), declarado como pendência.

**Why:** visto na revisão cega do PR #23 (2026-12-08).
**How to apply:** em todo PR `[<ID>]` de implementação, sobretudo os de risco alto que mexem na CLI ou no checkpoint.
