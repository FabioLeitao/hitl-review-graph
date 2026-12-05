# Spec: hitl-review-graph, V1

Status: aprovada em 2026-12-05. Implementação não iniciada.

## Objetivo
Demo pública e pequena que mostra LangGraph e LangChain em uso real: revisão de uma mudança de código
por três papéis (revisor, segurança, adversarial) com **aprovação humana** antes de qualquer saída final.

## Premissas (corrija se erradas)
1. Código novo, escrito do zero.
2. Entrada é um arquivo diff local e sintético. Nada de repositório privado nem de dados reais.
3. A demo não escreve no GitHub: a saída é um arquivo Markdown.
4. Modelos: Ollama local por padrão; qualquer API compatível com OpenAI (por exemplo FreeLLMAPI) como opção,
   configurada por `REVIEW_BASE_URL`, `REVIEW_API_KEY` e `REVIEW_MODEL`.
5. README e código em inglês, com README.pt_BR.md.

## Tecnologia
Python 3.12+, uv. `langgraph` (StateGraph, interrupt, checkpointer SQLite), `langchain-core`,
`langchain-ollama`, `langchain-openai`, `langchain-mcp-adapters`, `pytest`, `ruff`.
Versões fixadas no `uv.lock`. Antes de implementar, conferir cada API na documentação oficial da versão fixada.

## Fluxo
```
load_diff -> reviewer ----\
          -> security -----> adversarial -> human_gate (interrupt) -> write_report
                                  |              |-- reject -> end (sem relatório final)
                                  '-- achado sem evidência é descartado
```
- Estado tipado: diff, achados, decisões, métricas por nó.
- Achado: `{file, line, severity, claim, evidence}`; `evidence` precisa ser trecho existente no diff
  (conferido por código, não pelo modelo).
- No máximo 2 tentativas por chamada de modelo; depois o nó registra `inconclusive` e o grafo segue.
- Resposta do modelo validada por esquema; inválida conta como tentativa.

## Ferramentas e MCP
- Ferramenta LangChain `read_diff_hunk(file, line)`.
- Um servidor MCP mínimo, somente leitura, que expõe a mesma consulta e é consumido pelo grafo.

## Observabilidade
Um arquivo JSONL por execução: nó, modelo, tentativas, latência, tokens (quando o provedor informa),
resultado. Comando que resume uma execução em tabela. O JSONL local funciona sem serviço externo.
Rastreio no LangSmith é opcional e desligado por padrão; só liga por variáveis de ambiente definidas pelo
dono, só com dados sintéticos, e nunca nos testes. Conferir os nomes das variáveis na documentação oficial.

## Comandos
```
uv sync
uv run review run examples/vulnerable.diff --thread demo1   # para no human_gate
uv run review resume demo1 --approve                        # ou --reject
uv run review stats demo1
uv run pytest -q
uv run ruff check . && uv run ruff format --check .
uv run python eval/run.py                                   # avaliação, usa modelo real
```

## Estrutura
```
src/review_graph/  state.py graph.py nodes/ tools.py mcp_server.py telemetry.py cli.py
tests/             com modelo falso, sem rede
examples/          diffs sintéticos
eval/              casos com resposta esperada
docs/              diagrama e decisões
```

## Estilo
```python
def keep_grounded(findings: list[Finding], diff: Diff) -> list[Finding]:
    """Drop findings whose evidence is not a literal excerpt of the diff."""
    return [f for f in findings if diff.contains(f.file, f.evidence)]
```

## Testes
- Unitários: validação de achado, filtro de evidência, teto de 2 tentativas.
- Grafo: com modelo falso, parar no `human_gate`, retomar em outro processo, aprovar e rejeitar.
- Avaliação: pelo menos 5 diffs (4 com defeito plantado, 1 limpo). Publicar o resultado medido,
  com modelo, data e erros, mesmo que seja ruim.

## Limites
- Sempre: teste antes do commit; modelo falso nos testes; achado só com evidência conferida.
- Perguntar antes: dependência nova, criar o repositório público, publicar post sobre a demo.
- Nunca: segredo no repositório; código ou nomes de repositórios privados; escrever em repositório de
  terceiros; afirmar no README número que não foi medido.

## Pronto quando
1. Clone limpo: `uv sync && uv run pytest -q` passa sem rede (depois do sync).
2. Uma execução para no `human_gate`, o processo termina, e `resume` continua do checkpoint.
3. `--reject` não gera relatório final.
4. Achado com evidência inventada não aparece no relatório (há teste).
5. O grafo consome a ferramenta pelo servidor MCP (há teste).
6. `stats` mostra latência e tentativas por nó.
7. README com diagrama, como rodar, resultado da avaliação e limitações.

## Fora da V1
Interface web; comentar em PR real; RAG sobre a base de código; A2A; painéis ou avaliações dentro do LangSmith; multi-repositório.

## Decisões
- Repositório `FabioLeitao/hitl-review-graph`, licença MIT.
- Modelo local da avaliação: escolher medindo no hardware disponível.
