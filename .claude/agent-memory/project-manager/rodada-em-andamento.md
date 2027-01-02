---
name: rodada-em-andamento
description: Estado após a rodada 7 (2027-01-02): fila antiga fechada; só o PR #71 (piloto do gate HITL) e a #69
metadata:
  type: project
---

**Rodada 7 (2027-01-02, evento na #5).** Fila antiga (#57 a #67) fechada em 2027-01-01. Abertas: #69 (orjson sem patch publicado, conferir) e #5.

**PR #71:** piloto do gate HITL (`Revisão HITL: hitl-review-graph` no operacao.md). Não mesclar sem o gate: a skill instalada não tem a seção nem o `gate_hitl.py` (só no repo projectAgents). Esperando o operador.

**Não há `docs/plano.md`:** o `fila.py` falha; a fila sai das issues e PRs.

**How to apply:** o merge pelo PM já foi barrado pelo modo automático; pedir ao usuário nomeando o PR.
