---
name: project-testes-aceitacao
description: Padrões de erro recorrentes nos testes de aceitação do hitl-review-graph (IDs A4-*, caixa-preta, cobertura alegada)
metadata:
  type: project
---

- Arquivos `tests/test_acceptance_issue4*.py` já tiveram imports da aplicação (`review_graph.*`), o que quebra a caixa-preta. Sempre rode `git grep -n "from review_graph" <sha> -- 'tests/test_acceptance*'`.
- IDs `A4-*` vivem em `docs/desenho/4.md` (revisões R1-R3) e `4-c.md`. Cruze os IDs do desenho com os `def test_A4_*` e com os docstrings `"""A4-` também, porque os testes do dev (`tests/test_graph.py`) citam IDs de aceitação.
- Quando um PR remove um teste "porque o teste X cobre", leia o X: neste projeto a cobertura alegada já foi parcial (exceção numa só tentativa, sem assert do campo `error`).
- Helper que filtra a saída antes do assert (ex.: `table_rows` só com linhas de `NODES`) esvazia a cláusula "só N linhas": a linha a mais é descartada. Conte a saída inteira.
- Asserção de "sem texto de evidência no `.jsonl`" só vale num cenário com descarte (`dropped_findings`); no quickstart nada é descartado.
- Em teste pendente, procure `assert` em helper de preparação (`report()`, `returncode == 0` de perna que já funciona no `main`): vira `xfail` silencioso.

**Why:** padrões vistos nas revisões cegas dos PRs #12 e #20 (2026-12-07/08).
**How to apply:** em todo PR de testes do QA ou PR que mexa em testes de aceitação.
