---
name: aceitacao-convencoes
description: Aceitação no hitl-review-graph (uv, sem Docker): a regra está em docs/arquitetura.md e ADR-008; aqui só o que é difícil de ver de fora (tokens, grounding, armadilhas do xfail)
metadata:
  type: project
---

A estrutura da aceitação está registrada em `docs/arquitetura.md` (seção de testes) e na ADR-008 de
`docs/decisoes.md` (desde 2026-12-08): `tests/test_acceptance_<id>.py`, CLI em subprocesso, fixtures
em `tests/acceptance_data/`, pendente = `xfail(strict=True, raises=AssertionError)`, sem Docker.

**Why:** antes da ADR-008 a convenção vivia só nos PRs; agora o documento vale e esta nota só guarda o
que não está nele.

**How to apply:**
- [guarda] x [novo] (ADR-008): o desenho marca cada item; [guarda] entra sem marca, [novo] pendente, e o PR declara quais. A marca vale por função: se dividir um item, cada função pendente tem de falhar hoje.
- Preparação de teste pendente falha com `pytest.fail` (helper `prep`), nunca `AssertionError`. E como `raises=AssertionError` é estrito, chave ausente no `.jsonl` (`KeyError`) vira falha dura: use `e.get(...)` + `assert`.
- Conferir o motivo de cada xfail com `pytest --runxfail`: todos devem cair em `AssertionError` do comportamento novo.
- Grounding: `examples/vulnerable.diff` tem linhas novas 14 (segredo), 16 (f-string), 17 (return); o `fake_model_approve.json` aponta 13/15/16 (erra por 1).
- Tokens: o `fake://` não fornece; prove com stub OpenAI em 127.0.0.1 (`openai://` só aceita http em localhost), com `NO_PROXY`/`no_proxy` no env.
- `ruff format --check .` (CI) também formata blocos ```python dentro de `.md`: um desenho mal formatado derruba o CI de todo PR.
- `lint-here` roda pyright nos testes: override de `log_message` precisa de `(self, format: str, *args: object)`.
- Asserção sobre a saída do `stats` (ou qualquer tabela): comparar TODAS as linhas depois do cabeçalho, sem filtrar pelo valor esperado; um filtro por `NODES` escondeu a linha `human_gate` (bloqueante da revisão do PR #20).
- Recusa por estado (thread parada x já decidida): uma perna por estado, via `parametrize`, para a falha de uma não mascarar a outra no `xfail`.
- Ausência de texto sensível no `.jsonl`: procurar literais sem aspas (`SECRET`), porque aspas viram `\"` no JSON e a busca nunca casaria.
- Sem "Workspace" com pastas pré-criadas quando o item é "nada criado" (A-I4-3/4/5): `Workspace(create=False)` em `test_acceptance_i4.py`. O stderr do `uv run` traz um aviso do `tool.uv.dev-dependencies`: use `in`, nunca igualdade no stderr inteiro.
- Épico com um PR só (I4): um arquivo `test_acceptance_<épico>.py`, um `pending` comum, e o evento `testes-prontos` em cada issue com aceitação.
- Umask num teste de aceitação: `subprocess.run(..., umask=0o022)` só no filho; nunca `os.umask` no pytest. O umask varia entre as máquinas (o CI usa `022`); fixe-o no filho, nunca presuma.
- Desenho com escape `\uNNNN` pode chegar com o caractere cru no texto (I5, A-I5-5/D-I5-18: "tem X e não tem X"). Leia com `ascii()` e resolva pelo formato do contrato; aponte ao arquiteto. Nos testes e fixtures, só escapes, nunca o byte cru. U+2028 quebra `splitlines()`: use `split("\n")`.
- Pasta do checkpoint só de leitura no teste: restaure `checkpoints.db*` por glob num `finally` (o WAL cria `-wal`/`-shm` com o modo do banco).
- Reforço de aceitação depois de a tarefa estar no `main` (I4.12): entra sem marca; prove cada asserção nova com uma mutação no clone (mudar, rodar, `git checkout --`), já que não há xfail para mostrar que ela falha.
- Comando de caixa-preta que não recebe a pasta de saída (ex.: `show` sem `--reports-dir`): aponte a variável de ambiente da pasta (`HITL_REPORTS_DIR`) para o workspace do teste, para um `show` que grave ali ser pego. Confira também a listagem da pasta antes e depois (B1 do PR #46: a asserção no destino padrão passava com o mutante).
- Ao mutar no clone, se a restauração (`git checkout -- <arquivo>`) for recusada: um gate que pede informação se atende e o mesmo comando se repete; uma trava que proíbe não se contorna. Pare e avise a quem chamou, com o arquivo mutado e o comando de restauração pronto.
- Claim/fixture com caractere ou quebra especial: derive do quickstart em `tmp_path` ou gere o JSON em ASCII (fora do BMP vira par substituto). Leia o `.md` por `read_bytes().decode()`; `text=True`/`read_text` traduzem `\r` em `\n`.
- `file` com quebra de linha não é observável de fora: o grounding descarta o achado antes do relatório.
- `scripts/check-all.sh` não roda o `lint-here` (pyright): rode os dois; o pyright só aparece no `lint-here`.
- Chave nova que vale `null` (I7.1): `e.get(k) is None` passa antes da implementação. Assevere `k in e` e depois o valor. Guarda de "arquivo antigo": gere pela CLI, remova as chaves novas e compare o stdout inteiro, para o teste seguir valendo depois do dev.
