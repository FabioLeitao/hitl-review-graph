# Custos por rodada

| Rodada | Início | Total estimado | Observação |
|---|---|---|---|
| 1 | 2026-12-05 21:10 → 2026-12-07 | US$ 62,80 (PM 49,53; revisor 6,58; arquiteto 4,27; QA 1,64; outros 0,78) | PR #6 mesclado; externos: OpenCode US$ 0 (auto 222M tok, Nemotron FreeLLMAPI 31,3M, Nemotron free OpenRouter 18,3M, Luna/assinatura 15,1M) |
| 2 | 2026-12-07 17:30 → 2026-12-07 | US$ 18,01 (PM 11,04; revisor 5,53; arquiteto 1,30; outros 0,15) | PR #9 e #10 mesclados (#7 fechada); OC fez a maior parte dos testes (US$ 0); divisão OC/Claude no operacao.md; QA fica no Claude neste repo |
| 4 | 2026-12-08 15:56 → 2026-12-08 | US$ 70,48 (revisor-senior 17,78; backend 12,21; arquiteto 11,41; PM 11,12; revisor-cego 11,08; QA 6,35; outros 0,52) | #20, #23 (I3), #36, #38 (I4), #46 (I4.12) mesclados; OpenCode US$ 0 |
| 5 | 2026-12-08 23:43 → 2026-12-18 | US$ 15,97 (PM 7,25; backend 4,81; revisor-senior 2,16; revisor-cego 1,72; outros 0,05) | #51 mesclado; PR #53 (I5) aprovado, esperando o merge |
| 6 | 2026-12-18 19:15 → 2026-12-19 | US$ 18,25 (PM 7,19; revisor-senior 4,21; revisor-cego 3,50; QA 1,79; backend 1,33; outros 0,23) | #58 e #62 (I6) mesclados; #66 aprovado, esperando o merge |
| 7 | 2026-12-19 17:59 → 2027-01-02 | US$ 1,48 (PM 1,36; outros 0,13; 11 chamadas claude-sonnet-5-6 sem preço, fora do total) | nada pelo PM; #71 (piloto do gate HITL) aberto |
| 8 | 2027-01-02 09:54 | US$ 0,07 (39 chamadas claude-sonnet-5-6 sem preço, fora do total) | nada mesclado; piloto do gate HITL, #72 aberta |
| 9 | 2027-01-02 10:56 | US$ 0,18 (sessão sem agente 0,14; QA 0,03; cyber 0,01; claude-sonnet-5-6 e claude-opus-5-6 sem preço, fora do total) | #73 mesclado; #74 aberto; OpenCode e Hermes US$ 0 |
| 10 | 2027-01-02 12:00 | US$ 0,00 (claude-sonnet-5-6 e claude-opus-5-6 sem preço, fora do total) | #74 mesclado |
| 11 | 2027-01-02 14:16 | US$ 0,21 (I7.1 0,12; sem tarefa 0,09; claude-sonnet-5-6 e claude-opus-5-6 sem preço, fora do total) | #76 e #77 mesclados; #72 fechada |

## Rodada 4, desde 2026-12-08T15:56 UTC
US$ 70,48. Por tarefa: I3 25,71 · I4 17,61 · coordenação 11,12 · I4.12 5,11 · I5 3,21 · outros 7,72. Entregas: I3 (integração com o PA, E-I3-1 real passou), I4 (épico de 11 issues), I4.12. Externos: OpenCode no Auto (US$ 0). Chamou a atenção: I3 com três ciclos de revisão em risco alto; incidentes de índice compartilhado no clone. Evento: #5 issuecomment-7534938247.

## Rodada 3 (2026-12-07/08)
US$ 21,96 (PM 11,52 · revisor-senior 5,98 · revisor-cego 3,53 · qa 0,59 · builder 0,11). Entregas: #12 (I2-qa-ids), #14/#16 e release v0.1.0 (a7b5777). Externos: nenhum.

## Rodada 5, desde 2026-12-08T23:43 UTC
US$ 15,97. Por tarefa: coordenação 7,25 · sem tarefa 4,85 · I5 3,88. Entregas: #51; PR #53 (I5) revisado, esperando o merge.

## Rodada 6, desde 2026-12-18T19:15 UTC

US$ 18,25. Por tarefa: coordenação 7,19 · I6 6,58 · I5.12 1,91 · sem tarefa 1,54 · I4.13 0,36 · I5.7 a I5.10 0,68. Entregas: #58, #62 (I6), #59, #63; #66 revisado, esperando o merge.

## Rodada 7, desde 2026-12-19T17:59 UTC

US$ 1,48, sem as 11 chamadas do claude-sonnet-5-6 (sem preço na tabela). Por agente: PM 1,36; revisor-senior 0,08; sem agente 0,05. Nada mesclado pelo PM; #71 aberto, esperando o operador.

## Rodada 8, desde 2027-01-02T09:54 UTC

US$ 0,07 (sem agente), fora 39 chamadas do claude-sonnet-5-6 sem preço na tabela. Piloto do gate HITL: #71 rejeitado e não mesclado; #72 aberta.

## Rodada 9, desde 2027-01-02T10:56 UTC

US$ 0,18 (sem agente 0,14; qa-senior 0,03; cyber-senior 0,01), fora 122 chamadas do claude-sonnet-5-6 e 31 do claude-opus-5-6 sem preço. Por tarefa: I7.1 0,06; sem tarefa 0,12. #73 mesclado, #74 aberto. Externos (OpenCode, Hermes) US$ 0.

## Rodada 10, 2027-01-02

US$ 0,00 nos modelos com preço; fora do total, 45 chamadas do claude-sonnet-5-6 e 30 do claude-opus-5-6. #74 mesclado. Externos US$ 0.

## Rodada 11, desde 2027-01-02 14:16

Total US$ 0,21 (sessão sem agente 0,21). Por tarefa: I7.1 0,12; sem tarefa 0,09. Sem preço: claude-sonnet-5-6 (84 chamadas), claude-opus-5-6 (46). Entregas: #76 e #77; I7.2 (#78) aberta. Chamou a atenção: o grosso do gasto é dos modelos sem preço; OpenCode ficou preso esperando o gate.
