---
name: aceitacao-convencoes
description: Convenções da aceitação no hitl-review-graph (sem docs/arquitetura.md, sem Docker): onde ficam os testes, marca de pendente, como provar tokens e findings grounded de fora
metadata:
  type: project
---

Não há `docs/arquitetura.md` nem docker-compose; a aceitação segue a convenção dos PRs anteriores:
`tests/test_acceptance_<id>.py`, roda no `uv run pytest -q` do CI (`.github/workflows/ci.yml`, matriz 3.12/3.13 + ruff),
fixtures do provedor falso em `tests/acceptance_data/*.json` (`--model fake://<caminho>`), CLI via
`uv run python src/review_graph/cli.py`. Pendente = `pytest.mark.xfail(strict=True, raises=AssertionError)`.

**Why:** o arquiteto nunca registrou a estrutura; inventar Docker aqui seria fora do padrão do repo.

**How to apply:**
- Findings só são "grounded" se `evidence` bate com a linha nova do diff (file+line exatos); `examples/vulnerable.diff` + `fake_model_approve.json` dá kept=0. Use um diff próprio (ex.: `src/x.py` linha 2 `second_line = 2`).
- Tokens: o `fake://` não fornece; para provar de fora, suba um stub OpenAI-compatível em 127.0.0.1 (`openai://` aceita http só em localhost) com `REVIEW_BASE_URL/REVIEW_API_KEY/REVIEW_MODEL`.
- Desenho de tarefa "confirmar e documentar" (ex.: I3) costuma já estar atendido: sonde de fora antes; o que já passa entra sem marca, só a lacuna real vai pendente.
- `lint-here` roda pyright nos testes: override de `log_message` precisa da assinatura `(self, format: str, *args: object)`.
- Não há `scripts/check-all.sh` no repo; não há `.pre-commit-config.yaml`.
