---
name: feedback-custo-externo
description: Todo papel externo (QA, arquiteto, dev, revisor) que registre uso entra no report de custo do PM
metadata:
  type: feedback
---

Todo agente externo, em qualquer papel (QA, arquiteto, dev ou revisor), tem o uso integrado ao evento `custo` e ao `docs/custos.md` quando o harness dele registra uso (`opencode stats --cost`, `zero usage report`, codex, cursor, `freeapi.db` platform/model_id, cotas de assinatura como o Luna).

**Why:** o operador cobrou em 2026-12-07: "chamar ext não é desculpa para perder o controle dos custos". Um free tier com US$ 0 gasta franquia; assinatura gasta cota.

**How to apply:** ao abrir cada rodada, anote o harness e o modelo de cada externo; no fechamento, colha os números de cada harness usado na janela da rodada e some ao custo do Claude Code. Pedido equivalente enviado ao pa-pm (ai-memory, 2026-12-07) para virar regra do framework.
