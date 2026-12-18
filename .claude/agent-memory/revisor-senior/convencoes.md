---
name: convencoes
description: Convenções e fatos do processo do hitl-review-graph que as revisões precisam saber (lint, CI, ci_local, desenhos)
metadata:
  type: project
---

- O CI do GitHub (`.github/workflows/ci.yml`) roda só `ruff check`, `ruff format --check` e `pytest`. O pyright está adotado (`[tool.pyright]` no `pyproject.toml`) e só aparece no `lint-here`. O `lint-here` linta a árvore de trabalho, e o clone não troca para o commit do PR. Para conferir o pyright sem pôr o PR no disco, rode `git show <sha>:<arq>` e `git show origin/main:<arq>` em `mktemp`, e depois `uv run pyright --project pyproject.toml <tmp>` nas duas versões, comparando o resultado. O CI verde não cobre o pyright.
- Desde 2026-12-08 há `docs/decisoes.md` (ADR-001 a 012) e `docs/arquitetura.md`. A ADR-008 fixa a aceitação: [guarda] sem marca, [novo] com `xfail(strict=True, raises=AssertionError)` e a preparação com `pytest.fail`.
- O pytest do CI roda em `-qq` (`addopts` mais o `-q` do comando), sem a linha de resumo. Os `xfail` se contam pelos `x` da linha de progresso. `test_acceptance_i3.py` é o primeiro arquivo em ordem alfabética.
- A cyber deixa uma revisão `PENDING` na mesma conta, com o seu comentário em linha. Enquanto ela existir, o `gh pr review` falha ("one pending review per pull request"). Não submeta nem apague a revisão da cyber. Publique o texto com `gh pr comment` e avise o PM: a revisão formal, que a trava do merge lê, só sai depois. Isso aconteceu no PR #38.
- As decisões ficam no `docs/decisoes.md` (existe desde dez/2026) e na seção "Decisões" de cada `docs/desenho/<ID>.md`. O `HITL_REPORTS_DIR`/`HITL_CHECKPOINT_DIR` são contrato (`docs/arquitetura.md`): observá-los num teste de aceitação é caixa-preta.
- O `ci_local.py --commit` falhava no job `test` porque não expandia `${{ matrix.python-version }}` (`UV_PYTHON`) deste `ci.yml` (dez/2026, defeito do framework). Até ser corrigido, o vermelho do commit `test:` fica como pendência. Os commits `test:` não têm CI do GitHub próprio. Em 2026-12-18 (PR #53) ainda saía 4 (mais o alerta do `.ruff_cache/`): se o cego já rodou no mesmo SHA, não repita (teto de tentativas).
- O clone canônico costuma estar no branch do PR, com memórias de outros agentes sem rastreio que também existem no `main`. Por isso o `git switch` para o branch de memória é recusado. Não force: avise quem chamou. Outro agente pode trocar o branch do clone no meio da revisão. Antes de afirmar "reproduzido no `main`", confira se `git diff <main> HEAD -- src/ examples/ pyproject.toml uv.lock` está vazio. O PR de memória pode sair por plumbing, sem trocar o branch: `GIT_INDEX_FILE` temporário, `read-tree origin/main`, `update-index --cacheinfo`, `write-tree`, `commit-tree` e `push` do SHA para `refs/heads/memoria/revisor-pr<n>`.
- Códigos de saída da CLI (`I3.md`, item 3): 0, 1 para todo erro do programa (validação nova de argumento inclusive) e 2 só para erro do próprio `argparse`.
- O dev externo (opencode) entrega o desenho, os testes e a implementação no mesmo PR. Confira em cada PR a ordem `test:` → `feat:`, principalmente nos itens de risco alto.
- Um épico com rodada real do operador (E-<ID>-n) abre o PR antes dela. Enquanto o R da rodada real não estiver na issue, o veredito é `corrigir` (o modo autônomo mesclaria e o `Closes` fecharia o épico). Correção de código depois do "SHA do passo 7" obriga a repetir a rodada.
