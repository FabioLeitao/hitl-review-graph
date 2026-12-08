---
name: feedback-correcao-oc
description: Correções de testes de aceitação e de código vão ao OpenCode (dev externo), nunca a subagente Claude no haiku
metadata:
  type: feedback
---

Correção de PR de testes de aceitação ou de código vai ao OpenCode (painel herdr, persona do papel), não ao qa-senior/dev do Claude no haiku.

**Why:** em 2026-12-07 propus corrigir o A4-C4-4 do PR #9 com o qa-senior no haiku; o usuário: "nao, OC!". A linha `Dev externo:` do docs/operacao.md cobre testes de aceitação e correções.

**How to apply:** a regra de modelo haiku das instruções do PM vale só para tarefas que ficam com subagentes do Claude; o que a linha `Dev externo:` cobre vai ao OC.

## Revisão também vai ao OC (2026-12-07)
Ordem do operador: revisão de PR e conferência de correções vão ao OC, não ao revisor-senior.
**Why:** a regra dele é poupar tokens do Claude Code onde der; ele recusou a objeção "revisor não pode ser Auto".
**How to apply:** usar o OC (persona de revisão) com o texto fixo da skill revisar-pr; o revisor-senior só se o OC falhar 2× no mesmo objetivo.

## QA e arquiteto também vão ao OC (2026-12-07) — SUPERADA: QA e desenho alto ficam no Claude
Ordem do operador: todo o trabalho de QA e de arquitetura (desenho de qualquer risco) vai ao OC.
**Why:** poupar tokens do Claude Code onde der.
**How to apply:** não chamar qa-senior nem arquiteto-senior; despachar ao OC no herdr com a persona certa (Qa-Senior / arquiteto). Subagente Claude só se o OC falhar 2× no mesmo objetivo.

## Divisão (2026-12-07) — SUPERADA no QA pela seção "QA volta ao subagente qa-senior" abaixo
Operador: "segue o q fizer sentido fora, o q fizer sentido dentro".
- OC: correções de código, desenho baixo/padrão, 1ª revisão consultiva. (QA NÃO: fica no Claude, ver abaixo.)
- Claude: veredito final de merge (revisor-senior sonnet) e desenho de risco alto.
**Why:** poupar tokens do Claude sem deixar defeito entrar no main pelo Auto (rodada 2: diff vazio, contagem faltando).
**How to apply:** conferir o OC barato (diff, prova, CI), sem vigiar o painel. Nunca apresentar regra de outro projeto como regra deste.

## QA volta ao subagente qa-senior (2026-12-07)
Operador: "da proxima vez, o qa pode ser teu subagent". Testes de aceitação e correções de testes vão ao qa-senior (Claude), não ao OC.
**Why:** decisão do operador, neste repo (hitl-review-graph) ao menos: "QA pode ficar no claude, pq ele nao soube pedir pro OC e reclamou do q o OC fez" — a causa foi o PM, não o OC. ERRATA: o PM disse que o OC falhou 2× na correção de testes; era falso — o OC estava trabalhando (já tinha mudado o run_cli) e pedindo permissão para rodar a prova; o PM leu o painel errado e terminou por cima.
**How to apply:** QA = qa-senior (1ª versão no frontmatter, correção no haiku com a escalada). OC segue com correções de código, desenho baixo/padrão e 1ª revisão consultiva.

## Antes de declarar o OC pronto ou falho (lição 2026-12-07)
O `herdr agent wait` volta cedo neste painel. Antes de concluir: procurar `Permission required` no `pane read` e olhar `git diff` inteiro (não só --stat). Nunca chamar trabalho em andamento de falha.

## Vigiar o painel do OC (2026-12-07, cobrado pelo operador)
O PM fechou a rodada 2 e disse "nada rodando" com o OC ainda no /goal, pedindo permissão. Regras:
- Antes de dizer "nada rodando" ou fechar rodada: `herdr pane read w16:pS` e procurar `Permission required` / spinner.
- Quando o trabalho do OC acaba (merge ou entrega), encerrar o /goal na hora (Esc + mensagem "goal complete").
