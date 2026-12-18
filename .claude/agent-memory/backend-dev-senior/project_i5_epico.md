---
name: project-i5-epico
description: Lições do épico I5 (issues #40 a #45), branch tarefa/I5-epico, um PR só; checkpoint, umask, cerca, escape, telemetria
metadata:
  type: project
---

**Lições do I5 (issues #40 a #45):**

- A pré-checagem das pastas usa `dir_usable(path)` (nome escolhido para o D-I5-14), chamada no `run_command` depois do diff e antes do `ensure_writable_reports_dir`; a pasta do checkpoint é `checkpoint_db_path(...).parent`.
- A recusa por telemetria incompleta usa `telemetry_complete(thread_id, reports_path, metrics)`, só para `waiting`, logo depois da recusa por `incomplete`/`verdict`.
- O `SHOW_CONTROL_CHARS` é fixado pela ADR-019. O coordenador mandou NÃO ampliar a classe neste PR (tag block, U+FFF9-FFFB, U+180E, U+034F); isso virou issue à parte.
- Os testes de permissão devolvem a escrita num finalizer (`_chmod_back`), senão o `tmp_path` não é limpo; os de umask o restauram com `request.addfinalizer`.
- O D-I5-32 reproduz: com a pasta do checkpoint `0o555`, até a leitura do estado falha (`attempt to write a readonly database`), por causa do WAL.

Ver também [[project-i4-epico]].
