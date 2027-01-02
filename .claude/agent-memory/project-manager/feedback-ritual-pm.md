---
name: feedback-ritual-pm
description: Ritual do PM (projectAgents) antes de devolver a palavra, compactar ou dar clear
metadata:
  type: feedback
---

Antes de /clear, compactação ou fim de rodada, na ordem:
1. custo: `custos.py --desde <último evento custo> --evento`, publicar na #5;
2. linha e seção em `docs/custos.md`;
3. memória do PM (estado e próximo passo);
4. commit num branch a partir do origin/main, `git push origin HEAD:main`, voltar ao branch de antes (mensagem `Memória do PM: fim da rodada <n>`);
5. se o operador pedir: chirp (vault + gancho local), página durável e handoff do ai-memory.

**Why:** ordem do operador em 2027-01-02: anotar o ritual no repo antes de compactar ou limpar.

**How to apply:** sem esperar ele lembrar; sem trabalho rodando em subagente. Ver [[rodada-em-andamento]].
