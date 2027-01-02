---
name: feedback-sem-toil
description: O operador não cola chave nem roda comando que o PM pode rodar; revisão real é labop-review <diff>
metadata:
  type: feedback
---

Não devolver trabalho manual ao operador: o que o PM pode executar, executa.

**Why:** em 2027-01-02, pedir que ele colasse a API key do FreeLLMAPI gerou "NAO FAÇA MAIS TOIL PR MIM"; os wrappers do host já carregavam a chave sem exibir.

**How to apply:** rodada real com modelo = `labop-review <arquivo.diff>`. Nunca ler o arquivo de chave num comando solto (a trava `guard-seguranca` barra); antes de pedir algo ao operador, procurar wrapper em `~/.local/bin`.
