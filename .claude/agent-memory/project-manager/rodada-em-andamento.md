---
name: rodada-em-andamento
description: Estado após a rodada 9 (2027-01-02): #73 mesclado, PR #74 (I7.1) espera o operador
metadata:
  type: project
---

**Rodada 9 fechada (2027-01-02).** #73 (testes I7.1) mesclado. PR #74 (I7.1, SHA 71e6478) aberto: CI verde, revisor-cego deu ressalvas (parecer em .claude/revisao-cega/pr74-71e64782.md); falta o revisor-senior.

**Espera o usuário:** (1) alerta do ci_local.py (saída 4) em 4 arquivos de .ruff_cache; (2) matriz da cyber (matriz-invalida: tirar os campos `model` de ~/.config/claude-pm/cano-matriz-pr-luna-haiku.json, testado em cópia); (3) execução real com o provedor antes de fechar a #72 (recomendado antes do merge do #74, no mesmo PR).

**Sugestões do #74 sem destino ainda:** README sem reason/served_model; HTTP 200 malformado vira unexpected_error/schema_mismatch; sem teste ligando last_model a served_model; served_model passa U+0085/U+2028/U+202E.

**Não há `docs/plano.md`:** a fila sai das issues e PRs. #69 espera patch do orjson.

**How to apply:** no OpenCode, se o dev voltar a categorias antigas, é por ler comentário superado na #72.
