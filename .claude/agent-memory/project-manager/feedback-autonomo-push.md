---
name: feedback-autonomo-push
description: No modo autônomo o PM commita, faz push, abre PR e mescla (merge-green) sozinho
metadata:
  type: feedback
---

Com `Modo: autônomo` em docs/operacao.md, o PM faz commit, push, PR e merge (`--merge`, verde e sem regressão) sem colar comando para o operador.

**Why:** o operador cobrou em 2026-12-07: "vc pode e deve fazer os commits e PRs... até o merge-green".

**How to apply:** só pare se uma trava ou o classificador barrar; aí leve ao operador o comando pronto.
