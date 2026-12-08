---
name: rodada-em-andamento
description: Estado do projeto hitl-review-graph após a rodada 1 (fechada em 2026-12-07)
metadata:
  type: project
---

Rodada 1 fechada em 2026-12-07: PR #6 (I2, issue #4) mesclado em ccdc98e. Custo US$ 62,80 (Claude) + externos em franquia (docs/custos.md).

**Rodada 3 fechada (2026-12-08):** v0.1.0 publicada (tag assinada em a7b5777, Release com wheel e sdist). PyPI/TestPyPI só o operador. I2 (#4) fechada. Abertas: #8 (follow-ups de revisão), #18 (sdist por only-include). Memória do revisor-cego tem linha errada (project_release_prs.md:11, 'sdist sem exclude'): corrigir. Defeito do framework a reportar: revisor-cego.md:67 aponta memória para revisor-senior e manda push no main; builder faz polling com sleep.

**Pendente (anterior):**
- #8 [I2-followup]: sugestões abertas (S16, S2-S4, S7, S8, S10-S13, S15, chave `mcp_tool_calls` fora do contrato, README com `http://<gateway>`).
- Não há docs/plano.md: as tarefas vivem nas issues (I1, I2...).
- Defeito do framework a reportar ao pa-pm: ci_local.py não substitui `${{ matrix.python-version }}`; a trava do harness lê `$VAR/arq` no scratchpad como caminho do projeto.

**Why:** retomar sem reler o histórico.
**How to apply:** abrir a sessão nova pela fila (`fila.py`), começando pela #7 com o QA.

Dev externo: OpenCode. O FreeLLMAPI caiu 2x no Nemotron (stream/timeout); o Nemotron 3 Ultra (free) pelo OpenRouter, variant high, entregou a r4 sem cair. O teste dele do ExceptionGroup era só grep no código-fonte e o fix não funcionava: sempre rodar o caminho real.
