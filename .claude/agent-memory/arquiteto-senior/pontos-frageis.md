---
name: pontos-frageis
description: Pontos frágeis da arquitetura do hitl-review-graph (grounding, checkpoint msgpack, thread imutável) medidos em 2026-12-08
metadata:
  type: project
---

- **Grounding × modelo real:** o FreeLLMAPI erra a linha da evidência em ±1 com frequência (6/6 na rodada de 2026-12-08). Linha exata (G6 antiga) zerava o gate. A G7 (ADR-009) re-ancora até 3. Qualquer mudança de tolerância exige medição nova.
- **Checkpoint msgpack:** com `LANGGRAPH_STRICT_MSGPACK=true` e sem allowlist, o `resume` saía 0 com relatório vazio, em silêncio. Tipo novo no estado do grafo = entrada na allowlist (ADR-011); prefira dicts.
- **Thread repetida:** antes da I3, `resume` depois de decidido saía 0 e `run` repetido duplicava o `.jsonl`.
- **Suíte e `$HOME`:** até a I4, cinco testes de `test_cli.py` gravavam em `~/.hitl-reports` (sem `--reports-dir`). Medido em 2026-12-08. Toda regra que lê a pasta de relatórios pede um protótipo e a suíte rodada **duas vezes** seguidas.
- **Thread = checkpoint × evidência** (ADR-013/014): o estado decidido guarda `human_decision` e `report`, mas não `by`/`sha`/`ts`. Mudança no `resume` deve partir da tabela de estados do `docs/desenho/I4.md`.
- **Estado do grafo:** `get_state(cfg).next == ("human_gate",)` ⇔ parado no gate (langgraph 1.2.25).
- **SQLite em WAL** (medido 2026-12-08, I5): o saver configura o WAL ao abrir, então até a **leitura** falha (`attempt to write a readonly database`) com a pasta do checkpoint só de leitura. Com só o `.db` em `444` numa pasta com escrita, a leitura passa. Uma tentativa de escrita cria `-wal`/`-shm` com o modo do banco: consertar exige os três arquivos.
- **Formato do `.md`** (medido 2026-12-08 com `uv run --no-project --with markdown-it-py`): `Evidence: ```` na mesma linha nunca abriu cerca; o fechamento do 1º achado engolia o 2º. Premissa de Markdown se mede assim, sem pôr a lib no projeto.

**Why:** são os pontos que já quebraram ou quase quebraram a integração com o PA.
**How to apply:** em todo desenho que toque `state.py`, `cli.py` ou o checkpoint, conferir estes itens e testar no venv do projeto (sem Docker, `uv run --frozen`). Ver [[desenhos-corrigidos]].
