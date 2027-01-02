---
name: erros-recorrentes
description: Tipos de erro já achados nos PRs do hitl-review-graph (grounding, telemetria, testes, MCP, provedor) para procurar de novo
metadata:
  type: project
---

## Grounding (`Diff.contains` / `keep_grounded`)
- Casar a evidência por substring linha a linha deixa curingas: a linha vazia (corrigida na #4), uma linha só com espaços e um fragmento curto (`)`, `= `). Confira se as linhas do meio exigem igualdade exata e se a evidência só com espaços é rejeitada.
- Comparar com `strip()` torna o espaço insignificante, contra o C3.3 ("whitespace remains significant"). Confira também o ramo de uma linha só: a evidência só de espaços passa no `len >= 2`.
- Regra com caso "linha vazia **ou só de espaços**" (G4): o código costuma tratar só `== ""` e deixar a linha só de espaços cair no `endswith`/`startswith` das bordas. Sonde a primeira e a última linha só com espaços.
- Os testes de grounding costumam testar só o que o autor previu. Peça um caso com a linha do meio só de espaços e outro com a linha do meio parcial.
- Confira por leitura se o teste novo falha contra o código do commit anterior (rodá-lo fora do `ci_local.py` é barrado; ver `convencoes.md`). Um caso de borda cujo diff de teste não tem a condição (por exemplo, sem os espaços no fim) já passa no código antigo e não fixa o ramo.

## Telemetria e segredos
- Uma função de "redação" que não redige nada, somada a um campo lido com `getattr(obj, "attr", None)` de um atributo que não existe, faz o teste de "sem segredo" passar sem testar nada. Confira se o campo gravado tem valor de verdade.
- Chave nova num evento ou nas métricas testada só pela presença (`NODE_EVENT_KEYS`) ou no objeto intermediário (`NodeOutcome`): apagar a cópia para `metrics`/`.jsonl` não quebra nada. Peça um `run` que leia o valor no arquivo.
- Escrita atômica por `NamedTemporaryFile`/`mkstemp` + `os.replace` cria o arquivo final com modo `0600`, e não pelo umask. Confira se algum consumidor lê o arquivo com outro usuário.
- Um JSONL aberto em modo append duplica linhas quando a mesma thread roda de novo. Confira a ordem e a unicidade no `stats`.
- Guarda que olha só o checkpoint (`checkpoints.db`) enquanto a evidência mora no `--reports-dir`: apagar uma pasta e não a outra reabre a thread e mistura eventos/`.md` antigos. Confira também os README que mandam "apagar o checkpoint".
- Decisão irreversível gravada (checkpoint) antes da evidência (`.md`, evento): um `OSError` na escrita deixa a decisão sem evidência e sem como repetir. A CLI só captura `ValueError`.
- Pré-checagem de pasta que usa `Path.exists()` (o `dir_usable` da I5.3) segue o link: um symlink pendente passa como "não existe", e o `mkdir(exist_ok=True)` depois dá `FileExistsError` cru. Sonde o link pendente; o certo é `os.path.lexists`.
- Antes de afirmar "exceção X não é capturada", confira a hierarquia: `UnicodeEncodeError`/`UnicodeDecodeError` herdam de `ValueError`, e o `main` captura `(ValueError, OSError)`. Já o `ormsgpack` recusa string com surrogate com `TypeError`, que o `main` não captura.

## Testes
- Um teste de aceitação alterado num commit `feat:` (troca de fixture, asserção nova sobre um campo inventado pela implementação) aparece na pré-checagem. Separe esses casos dos commits que só tiram `xfail`, que são legítimos.

- Na rodada de correções, um commit `test:` pode trazer código de produção e nenhum dos testes do título, com os testes chegando nos `fix:`. Confira o `git log --stat` de cada commit, não só a mensagem.
- Teste de integração que aceita o resultado de erro (`result in ("found", "not_found", "error")`) passa com a integração quebrada. Rode o caso e peça a asserção do resultado bom.
- Na seção "Desvios do processo", "será justificado na próxima rodada" adia o problema e não o justifica: o bloqueante continua.
- O `run_cli` das aceitações copia o `os.environ` e só acrescenta: um teste de "variável ausente" que não a remove depende do host (com `REVIEW_API_KEY` exportada, sai 0). Rode o teste com a variável exportada. O conserto certo é `os.environ.copy()` + `pop` da variável. Um ambiente mínimo montado do zero descarta o `UV_PYTHON` do CI (`ci.yml`), e então o `uv run` do subprocesso segue o `.python-version` (3.12) e recria o `.venv` no meio da suíte do job 3.13.
- Corrigir isso montando um ambiente mínimo (`{"PATH":..., "HOME":...}`) é pior: some o `UV_PYTHON`/`VIRTUAL_ENV` e o `uv run` do subprocesso **apaga e recria o `.venv`** com o Python do `.python-version` no meio da suíte. O certo é `os.environ.copy()` + `pop` só da chave em teste. O CI verde não mostra isso (saída do subprocesso capturada): confira pelo código ou num projeto descartável, nunca no `.venv` do clone.
- Teste de erro HTTP que só confere `inconclusive attempts=2` passa igual com a porta fechada. Peça o contador de requisições no servidor local (2 por nó).
- "Nada foi criado" conferido com `rglob` filtrado por `is_file()` deixa passar um diretório vazio (`checkpoints/`). Peça `list(tmp_path.rglob("*")) == [entrada]`.
- Helper que filtra as linhas pelo conjunto esperado (`if col0 in NODES`) antes de uma asserção de "só N linhas" a torna infalsificável: a linha extra some no filtro. Compare todas as linhas depois do cabeçalho.
- Asserção sobre `\r` no stdout de um `subprocess.run(text=True)` é vazia: as quebras universais traduzem `\r` em `\n`. Só vale em bytes.
- Guarda de "vizinhos fora da classe" (escape do `show`) costuma trazer só o vizinho de baixo de cada faixa. Peça os dois lados, senão uma faixa alargada para cima passa.
- Recusa por estado (thread parada x já decidida): a aceitação costuma testar só o estado mais fácil de montar. Peça uma perna por estado que o contrato ou a ADR cita.
- No PR de testes do QA, o `xfail` estrito para na primeira asserção que falha. As seguintes nunca rodam no CI: a segunda metade de um teste de "falha repetível" e os acréscimos do QA ao texto do desenho. Reproduza-as com a CLI do `main`, numa pasta `mktemp`.
- Caractere bidi ou invisível cru no código do teste (U+202E, U+2028), com um comentário que diz "só escapes". Para achar: `ruff check --select PLE2502` e `grep -nP '[\x{202a}-\x{202e}\x{2028}\x{2066}-\x{2069}]'`. A ferramenta Write converte `\uNNNN` no caractere cru: passe o mesmo grep no corpo da revisão antes de publicar.
- A regex de máquina do `prechecagem.py` só pega caminhos. Leia o diff da memória dos agentes atrás de valores de uma máquina (o umask `007` do operador, um hostname): é o bloqueante "volta ao autor".
- Aceitação escrita depois da implementação nasce verde e sem `xfail`: confira que discrimina com um controle (mesma fixture com a evidência válida deve dar `kept=1`). Asserção "não escreveu em X" é vazia se o comando não recebe X: o `show` não tem `--reports-dir`, então um defeito gravaria no `HITL_REPORTS_DIR` da fixture `autouse` do `conftest`, nunca no `--reports-dir` do teste (PR #46; o D-I4-28 tem o mesmo ponto cego). Antes de sugerir uma asserção assim, confira o parser.
- Tirar uma asserção para "resolver" um bloqueante pode deixar um critério da issue sem teste (o critério 5 da #4, "has test"). Confira com `git grep` se o critério ainda tem teste. Vale também para teste **removido** "porque já está coberto por X": leia o corpo de X. No #12, X só levantava a exceção na 1ª tentativa, e nenhum teste conferia mais o `NodeOutcome.error`.

## MCP
- O SDK `mcp` converte uma exceção do tool (inclusive `McpError`) num resultado com `isError=True` e a mensagem como texto. Um cliente que ignora o `isError` trata o erro como resposta válida.
- Chamada `stdio` sem prazo e exceção que não é `ValueError` fazem o `run` travar ou sair com traceback (a CLI só captura `ValueError`).
- Exceção lançada **dentro** do `async with stdio_client(...)`/`ClientSession(...)` sai embrulhada em `ExceptionGroup` (task group do anyio 4). Um `except MinhaErro` fora deles não a pega. O MCP é chamado sobre os achados crus do modelo, antes do `keep_grounded`, então um `file="../x"` inventado dispara o caminho de erro.

## Provedor HTTP (`urllib`)
- Chamada que pode falhar dentro de um `except` (`e.read()` no `HTTPError`) escapa dos `except` irmãos e troca a causa registrada. O `urllib` só embrulha em `URLError` a falha do envio: na leitura sobem `TimeoutError`, `RemoteDisconnected` e `IncompleteRead`.
- Motivo em categoria fechada, criado para diagnóstico: liste as causas reais que caem na mesma categoria. Resposta vazia, cerca markdown, prosa e JSON truncado são todos `json_invalid` no pydantic.
- O `urllib` segue 301/302/303 de um POST copiando o `Authorization` para qualquer host. Exemplos com `http://` mandam o Bearer em texto aberto.

## Empacotamento (sdist do hatchling)
- O hatchling só lê o `.gitignore` da raiz. Ignora o `.gitignore` aninhado (`.claude/seguranca/`) e o ignore global do git (`.ai-memory.toml`, `.claude/settings.local.json`). Um `exclude` pontual só cobre o que vazou da última vez. Confira a lista do sdist sem pôr o PR no disco: `SdistBuilder(root, config=tomllib.loads(git show <sha>:pyproject.toml)).recurse_included_files()` contra o `git ls-files`, com o `main` como controle.

## Documentação
- `.md` editado por script num commit `fix:` pode gravar `\n` como texto e engolir títulos. Rode `git show <sha>:<doc> | grep -nF '\n'` nos documentos que o PR muda.
- Um guarda novo no código (por exemplo, recusar `http://`) quebra o exemplo do README que ninguém atualizou. Confira os exemplos contra as validações novas.
- Um PR com `Closes #<n>` e um README desatualizado deixa aberto o critério "README com diagrama, como rodar, resultados e limitações" da issue.
- Um commit de docs com o resultado de uma rodada real acrescenta a seção nova, mas deixa no mesmo README as frases antigas de "não exercitado", e o resumo dos números diverge da fonte citada. Faça `grep` pelas frases que o desenho manda tirar e confira cada número contra o comentário-fonte.
- Um commit "só de docs" de um épico leva junto uma mudança no `docs/operacao.md` (modo, `Dev externo:`). Sem a ordem do operador registrada (#5 ou a issue da tarefa), é bloqueante: a mudança sai do PR e vai ao `main` pelo PM.
