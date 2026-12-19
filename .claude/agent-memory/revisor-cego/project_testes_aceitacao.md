---
name: project-testes-aceitacao
description: Padrões de erro recorrentes nos testes de aceitação do hitl-review-graph (IDs A4-*, caixa-preta, cobertura alegada)
metadata:
  type: project
---

- Arquivos `tests/test_acceptance_issue4*.py` já tiveram imports da aplicação (`review_graph.*`), o que quebra a caixa-preta. Sempre rode `git grep -n "from review_graph" <sha> -- 'tests/test_acceptance*'`.
- IDs `A4-*` vivem em `docs/desenho/4.md` (revisões R1-R3) e `4-c.md`. Cruze os IDs do desenho com os `def test_A4_*` e com os docstrings `"""A4-` também, porque os testes do dev (`tests/test_graph.py`) citam IDs de aceitação.
- Quando um PR remove um teste "porque o teste X cobre", leia o X: neste projeto a cobertura alegada já foi parcial (exceção numa só tentativa, sem assert do campo `error`).
- `xfail(strict=True, raises=AssertionError)` com helper `ok()` (que também dá `AssertionError`) na preparação: falha de setup vira xfail silencioso. O log `-q` do CI só mostra o `x` (ache a posição pela ordem de coleta); prove o motivo reproduzindo de fora contra a CLI do `main`.
- Desenhos "confirmar e documentar" (ex.: I3) especificam o que já existe: o QA entra testes sem marca. Confira se o único pendente tem item `D-*` e critério na issue, senão a marca fica esquecida.
- Asserção de "não escreveu" só vale se o comando chega ao diretório observado: o `show` não tem `--reports-dir` e grava no padrão (`~/.hitl-reports`), então conferir `ws.reports` depois dele é vazio. Cruze cada asserção de efeito com o parser em `cli.py`.
- Helper que filtra a saída antes do assert (ex.: `table_rows` só com linhas de `NODES`) esvazia a cláusula "só N linhas": a linha a mais é descartada. Conte a saída inteira.
- Asserção de "sem texto de evidência no `.jsonl`" só vale num cenário com descarte (`dropped_findings`); no quickstart nada é descartado.
- Em teste pendente, procure `assert` em helper de preparação (`report()`, `returncode == 0` de perna que já funciona no `main`): vira `xfail` silencioso.
- Testes de recusa (saída 1 + mensagem) costumam não conferir que nada foi gravado: bytes do `.jsonl`/`.md` e pastas não recriadas. O README promete "exit 1 → nothing is written"; cobre isso.
- O `cli()` dos testes usa `text=True`: as quebras universais traduzem `\r` no stdout, então `"\r" not in res.stdout` nunca falha. Só vale nos bytes (`.md` por `read_bytes`).
- Confira o vermelho do `-q` do CI pelo padrão de `x`/`.` na ordem de coleta (ex.: `xx.xx.xxx`), nos dois jobs (3.12 e 3.13).

- Compare o SHA dos gates (`CHECK_ALL_EXIT`/`LINT_HERE_EXIT`) na descrição com o head: um commit de limpeza posterior fica sem atestado (PR #66).
- Antes de acusar vizinho de faixa sem teste na aceitação, cruze com os testes D do dev (`tests/test_cli.py`, parametrizados).

**Why:** padrões vistos nas revisões cegas dos PRs #12 e #20 (2026-12-07/08) e #46 (2026-12-08).
**How to apply:** em todo PR de testes do QA ou PR que mexa em testes de aceitação.
