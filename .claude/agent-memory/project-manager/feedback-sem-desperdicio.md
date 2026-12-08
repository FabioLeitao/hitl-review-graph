---
name: feedback-sem-desperdicio
description: operador odeia desperdício de tokens; nada de verificação repetida, polling ou relato longo
metadata:
  type: feedback
---
Evitar qualquer passo que não muda o resultado: suíte rodada de novo em diff só de docs, suíte rodada duas vezes, polling com sleep, respostas longas.

**Why:** na release 0.1.0 o builder gastou ~17 min e ~95k tokens num diff de 4 arquivos (pytest 2x, sleep de 170 s); o operador cobrou com força ("zero ganho, só desperdiça tokens").
**How to apply:** brief do tamanho da tarefa; contagem de testes pelo log do CI; respostas curtas. Regras de versão em docs/operacao.md.
