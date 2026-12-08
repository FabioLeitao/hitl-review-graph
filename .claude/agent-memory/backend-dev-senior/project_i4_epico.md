---
name: project-i4-epico
description: Lições do épico I4 (issues #25 a #35), branch tarefa/I4-epico, um PR só por ordem do operador
metadata:
  type: project
---

**Lições do I4 (issues #25 a #35):**

- `tarefa-iniciada` e o rótulo `em andamento` foram postos em cada issue do épico (#25 a #35), não só na primeira: a auditoria lê por issue.
- O `mcp.client.stdio.stdio_client` fixa `errlog=sys.stderr` na primeira importação. Um teste que importa o grafo pela primeira vez sob `capsys` (sem fileno) ou `capfd` (fechado depois) quebra os testes seguintes que passam pelo nó reviewer com `diff_path`. Por isso o `tests/conftest.py` importa `mcp.client.stdio` no início da sessão, e os testes do I4 que passam pelo grafo usam `capfd`.
- O `tests/conftest.py` aponta `HITL_REPORTS_DIR`/`HITL_CHECKPOINT_DIR` para `tmp_path_factory.mktemp`, fora do `tmp_path` do teste (o D-I4-13 lista o `tmp_path`).
- A ordem dos commits segue a "Sequência" do desenho, inclusive o `refactor:` da I4.3 no passo 3, antes dos `feat:` dos passos seguintes; isso é declarado no PR.
- A recuperação da evidência (ADR-013) não chama `graph.invoke`: lê `human_decision` e `report` do estado do checkpoint (`thread_state`).

Ver também [[project-i3-integracao-pa]].
