---
name: project-i6-epico
description: Lições do épico I6 (issues #55, #56, #52, #47), branch tarefa/I6-followups, um PR só
metadata:
  type: project
---

**Lições do I6:**

- A recusa por telemetria incompleta termina com `(reports dir: <caminho>)` (ADR-023); os testes comparam o stderr inteiro.
- Um `file` com `\n` nunca é ancorado (o `Diff` divide em `\n`); só `\r` chega à linha `File:` do relatório.
- `addopts` já tem `-q`: com outro `-q` o pytest não imprime a linha de resumo.

Ver também [[project-i5-epico]].
