---
name: rodada-em-andamento
description: Estado do projeto hitl-review-graph após a rodada 1 (fechada em 2026-12-07)
metadata:
  type: project
---

Rodada 1 fechada em 2026-12-07: PR #6 (I2, issue #4) mesclado em ccdc98e. Custo US$ 62,80 (Claude) + externos em franquia (docs/custos.md).

**Pendente (próxima rodada):**
- #7 [I2-qa]: QA escreve A4-C3-6, A4-R2-1, A4-C4-3 e A4-C4-4 (desenho 4.md, revisão de 2026-12-07). A #4 fecha quando a #7 entrar.
- #8 [I2-followup]: sugestões abertas (S16, S2-S4, S7, S8, S10-S13, S15, chave `mcp_tool_calls` fora do contrato, README com `http://<gateway>`).
- Memória do revisor-senior sem commit no disco (.claude/agent-memory/revisor-senior/): commitar num branch de memória dele.
- Não há docs/plano.md: as tarefas vivem nas issues (I1, I2...).
- Defeito do framework a reportar ao pa-pm: ci_local.py não substitui `${{ matrix.python-version }}`; a trava do harness lê `$VAR/arq` no scratchpad como caminho do projeto.

**Why:** retomar sem reler o histórico.
**How to apply:** abrir a sessão nova pela fila (`fila.py`), começando pela #7 com o QA.

Dev externo: OpenCode. O FreeLLMAPI caiu 2x no Nemotron (stream/timeout); o Nemotron 3 Ultra (free) pelo OpenRouter, variant high, entregou a r4 sem cair. O teste dele do ExceptionGroup era só grep no código-fonte e o fix não funcionava: sempre rodar o caminho real.
