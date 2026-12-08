---
name: convencoes
description: Convenções e fatos do processo do hitl-review-graph que as revisões precisam saber (lint, CI, ci_local, desenhos)
metadata:
  type: project
---

- O CI do GitHub (`.github/workflows/ci.yml`) roda só `ruff check`, `ruff format --check` e `pytest`. O pyright está adotado (`[tool.pyright]` no `pyproject.toml`) e só aparece no `lint-here`. O `lint-here` linta a árvore de trabalho, e o clone não troca para o commit do PR. Para conferir o pyright sem pôr o PR no disco, rode `git show <sha>:<arq>` e `git show origin/main:<arq>` em `mktemp`, e depois `uv run pyright --project pyproject.toml <tmp>` nas duas versões, comparando o resultado. O CI verde não cobre o pyright.
- As decisões estão em `docs/decisoes.md` (ADR-001 a ADR-016 em dez/2026) e na seção "Decisões" de cada desenho. Ainda não há `docs/plano.md`.
- A cyber deixa uma revisão `PENDING` na mesma conta, com o seu comentário em linha. Enquanto ela existir, o `gh pr review` falha ("one pending review per pull request"). Não submeta nem apague a revisão da cyber. Publique o texto com `gh pr comment` e avise o PM: a revisão formal, que a trava do merge lê, só sai depois. Isso aconteceu no PR #38.
- O `ci_local.py --commit` falhava no job `test` porque não expandia `${{ matrix.python-version }}` (`UV_PYTHON`) deste `ci.yml` (dez/2026, defeito do framework). Até ser corrigido, o vermelho do commit `test:` fica como pendência. Os commits `test:` não têm CI do GitHub próprio.
- Códigos de saída da CLI (`4.md`): 0 ou 1, e "não existe código 2". Validação nova de argumento tem de sair com 1.
- O clone canônico costuma estar no branch do PR, com memórias de outros agentes sem rastreio que também existem no `main`. Por isso o `git switch` para o branch de memória é recusado. Não force: avise quem chamou.
- O dev externo (opencode) entrega o desenho, os testes e a implementação no mesmo PR. Confira em cada PR a ordem `test:` → `feat:`, principalmente nos itens de risco alto.
