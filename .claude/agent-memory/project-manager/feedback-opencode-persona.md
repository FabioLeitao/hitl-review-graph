---
name: feedback-opencode-persona
description: No OpenCode como dev externo, trocar para a persona do papel antes de enviar; avisar no chat qualquer etapa do fluxo pulada
metadata:
  type: feedback
---

Antes de mandar missão ao OpenCode, trocar o agente primário para a persona do papel (dev backend = `Backend-Dev-Senior`, shift+tab) e conferir o rodapé. Nunca enviar no `Build` padrão.

**Why:** em 2026-12-05 o primeiro `/goal` da issue #4 foi no `Build` padrão e o usuário reclamou: "vc usou o oc em build padrao sem chamar o dev-sr".

**How to apply:** depois do `agent start` e antes do `/goal`; skill `operar-opencode`, seção "Personas".

Na mesma rodada, a #4 foi entregue sem desenho nem testes do QA sem dizer isso no chat. Etapa do fluxo pulada se diz ao usuário antes. Antes do merge da #4: revisor-senior e conferência dos 7 critérios; QA se o usuário pedir.
