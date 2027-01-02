---
name: rodada-em-andamento
description: Estado após a rodada 7 (2027-01-02): fila antiga fechada; só o PR #71 (piloto do gate HITL) e a #69
metadata:
  type: project
---

**Rodada 7 (2027-01-02, evento na #5).** Fila antiga (#57 a #67) fechada em 2027-01-01. Abertas: #69 (orjson sem patch publicado, conferir) e #5.

**Gate HITL testado (2027-01-02):** #71 rejeitado pelo operador (bloqueio confirmado), não mesclar; fechar só por ordem. Wrapper do host: `hitl-gate run|show|approve|reject|check <pr>` (aprovar/rejeitar é só do operador). Instalação global do framework não foi atualizada (o operador quer passos pontuais, só neste repo). #72 [I7.1]: nós inconclusive sem motivo.

**Rodada 8 fechada (2027-01-02).** Próximo: "continue" → #72 (gate inconclusive). #71 aberto até o operador mandar fechar. Caminho approve do gate não testado hoje.

**Não há `docs/plano.md`:** o `fila.py` falha; a fila sai das issues e PRs.

**How to apply:** o merge pelo PM já foi barrado pelo modo automático; pedir ao usuário nomeando o PR.
