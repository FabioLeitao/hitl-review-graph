---
name: convencoes
description: Convenções e fatos do processo do hitl-review-graph que as revisões precisam saber (lint, CI, ci_local, desenhos)
metadata:
  type: project
---

- O CI do GitHub (`.github/workflows/ci.yml`) roda só `ruff check`, `ruff format --check` e `pytest`. O pyright está adotado (`[tool.pyright]` no `pyproject.toml`) e só aparece no `lint-here`. O `lint-here` linta a árvore de trabalho, e o clone não troca para o commit do PR. Para conferir o pyright sem pôr o PR no disco, rode `git show <sha>:<arq>` e `git show origin/main:<arq>` em `mktemp`, e depois `uv run pyright --project pyproject.toml <tmp>` nas duas versões, comparando o resultado. O CI verde não cobre o pyright.
- `docs/decisoes.md` existe desde o desenho I3 (ADR-001 a ADR-012); ainda não há `docs/plano.md`. Leia as ADR citadas no desenho do PR.
- O `ci_local.py --commit` falhava no job `test` porque não expandia `${{ matrix.python-version }}` (`UV_PYTHON`) deste `ci.yml` (dez/2026, defeito do framework). Até ser corrigido, o vermelho do commit `test:` fica como pendência. Os commits `test:` não têm CI do GitHub próprio. Ele também sai 4 acusando `.ruff_cache/` como configuração de agente (falso positivo do §4.1). O teto de 2 tentativas vale entre o revisor-cego e o revisor-senior: se o cego já gastou as duas, não rode de novo.
- Códigos de saída da CLI (`4.md`): 0 ou 1, e "não existe código 2". Validação nova de argumento tem de sair com 1.
- O clone canônico costuma estar no branch do PR, com memórias de outros agentes sem rastreio que também existem no `main`. Por isso o `git switch` para o branch de memória é recusado. Não force: avise quem chamou.
- O dev externo (opencode) entrega o desenho, os testes e a implementação no mesmo PR. Confira em cada PR a ordem `test:` → `feat:`, principalmente nos itens de risco alto.
- Um épico com rodada real do operador (E-<ID>-n) abre o PR antes dela. Enquanto o R da rodada real não estiver na issue, o veredito é `corrigir` (o modo autônomo mesclaria e o `Closes` fecharia o épico). Correção de código depois do "SHA do passo 7" obriga a repetir a rodada.
