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
