# hitl-review-graph

A LangGraph-based code review system with multi-role reviewers and a human approval gate.

**Português (Brasil):** [README.pt_BR.md](README.pt_BR.md)

## What it is

This system executes a review graph using LangGraph. The graph loads a diff, runs three reviewer nodes (reviewer, security, adversarial) that call an injectable model provider, and stops at a human approval gate (`human_gate`). When the operator approves, the `write_report` node emits a grounded report that only includes findings whose evidence exists verbatim in the diff.

## Diagram

```mermaid
flowchart TD
    START --> load_diff
    load_diff --> reviewer
    reviewer --> security
    security --> adversarial
    adversarial --> human_gate
    human_gate -->|approve| write_report
    human_gate -->|reject| END
    write_report --> END
```

Nodes:
- `load_diff` – loads the diff into state
- `reviewer` – first reviewer node (code issues)
- `security` – security-focused reviewer node
- `adversarial` – adversarial reviewer node (tries to break the code)
- `human_gate` – interrupts and waits for human approval or rejection
- `write_report` – writes the final grounded report

## How to run

```bash
uv sync
uv run pytest -q
```

### Quickstart with fake provider

The first line runs the review and stops at `human_gate`; the second shows the report the approve will write, so the human sees it before deciding; the third approves it and writes the report (three findings, lines 14, 16 and 17 of `src/auth.py`):

```bash
uv run review run examples/vulnerable.diff --thread demo1 --model fake://examples/fake_model_quickstart.json
uv run review show demo1
uv run review resume demo1 --approve --model fake://examples/fake_model_quickstart.json
```

Then view the per-node stats:

```bash
uv run review stats demo1
```

A thread is single-use: `run` on a thread that already has a checkpoint, or whose `<thread>.jsonl` or `<thread>.md` already exists in `--reports-dir`, is refused (`already exists`), and so is `resume` on a thread already decided or whose `<thread>.jsonl` already has a `human_decision` (`is not waiting at human_gate`), unless its evidence is missing (see "cannot write evidence" below). To rerun the quickstart, use a new `--thread`; deleting only the checkpoint dir does not free the thread, because the evidence in `--reports-dir` (default `~/.hitl-reports`) still identifies it.

Flags:
- `review run` requires `diff` (positional) and `--thread`; optional `--checkpoint-dir`, `--reports-dir`, `--model`
- `review resume` requires `thread` (positional) and either `--approve` or `--reject`; optional `--by`, `--sha`, `--checkpoint-dir`, `--reports-dir`, `--model`
- `review show` requires `thread` (positional); optional `--checkpoint-dir`
- `review stats` requires `thread` (positional); optional `--checkpoint-dir`, `--reports-dir`

### Real provider (FreeLLMAPI)

The CLI accepts an optional `--model` flag to use a real model provider. The only implemented real provider is an OpenAI-compatible endpoint (FreeLLMAPI is the chosen gateway; it was exercised in the real round E-I3-1).

**Environment variables required:**
- `REVIEW_BASE_URL` — Base URL of the OpenAI-compatible API (e.g., `https://<your-gateway-host>/v1`)
- `REVIEW_API_KEY` — API key for the provider
- `REVIEW_MODEL` — Model name (e.g., `gpt-4o-mini`)

Plain `http://` is accepted only for `127.0.0.1` and `localhost`.

**Optional:** `REVIEW_API_TIMEOUT` (provider call, default 60 seconds) and `REVIEW_MCP_TIMEOUT` (whole MCP session of one lookup, default 30 seconds).

**Usage:**
```bash
export REVIEW_BASE_URL=https://<your-gateway-host>/v1
export REVIEW_API_KEY=your-api-key
export REVIEW_MODEL=gpt-4o-mini
uv run review run examples/vulnerable.diff --thread real1 --model openai://freellmapi
```

**Important:** Only the fake provider (`fake://...`) and a local fake HTTP endpoint have been verified in tests. The real FreeLLMAPI provider was exercised in the real round E-I3-1 (2026-12-08, SHA `cd499c4`, model `poolside/laguna-xs-2.1` via auto, 10.5 s). The opt-in smoke test with `REVIEW_API_KEY`, `REVIEW_REAL_PROVIDER_SMOKE=1`, and `REVIEW_SMOKE_MODEL_SPEC` remains available for ad-hoc runs.

## Using it as the projectAgents HITL gate

`hitl-review-graph` can be the optional human-in-the-loop gate of the projectAgents (PA). The PA talks to it only through the CLI and the output files below.

**Thread convention.** One thread per reviewed commit: `pr<n>-<sha8>`, where `n` is the PR number and `sha8` the first 8 lowercase hex characters of the head SHA (for example `pr4-a1b2c3d4`). A new attempt on the same SHA uses `pr<n>-<sha8>.<k>` (`k` = 2, 3, ...). The tool only validates `^[A-Za-z0-9._-]+$` without `..`; it does not read the SHA from the thread name.

**Commands.**

```text
review run <diff> --thread <id> [--checkpoint-dir D] [--reports-dir R] [--model SPEC]
review resume <id> (--approve | --reject) [--by WHO] [--sha SHA] [--checkpoint-dir D] [--reports-dir R] [--model SPEC]
review show <id> [--checkpoint-dir D]
review stats <id> [--checkpoint-dir D] [--reports-dir R]
```

- `--by WHO`: who decided, 1 to 200 characters, no control characters. Without it, the decision records `"by": null`.
- `--sha SHA`: the full SHA of the reviewed commit, exactly 40 lowercase hex characters. Without it, `"sha": null`. It is not checked against the thread name or the diff.
- `run` prints one line per node, `<node>: <ok|inconclusive> attempts=<n> kept=<k> dropped=<d>`, and then `paused at human_gate: thread <id>`. `resume` prints nothing on stdout.
- `show` reads the checkpoint, without creating or changing anything, and prints the report the approve writes, followed by a newline. Control characters (U+0000 to U+001F except newline and tab, U+007F and U+0080 to U+009F), the soft hyphen (U+00AD), the Arabic letter mark (U+061C), the zero-width and direction marks (U+200B to U+200F), the line and paragraph separators and bidi embeddings (U+2028 to U+202E), the invisible operators (U+2060 to U+2064), the bidi isolates (U+2066 to U+2069), the BOM (U+FEFF), the tag block (U+E0000 to U+E007F), the interlinear annotation anchors (U+FFF9 to U+FFFB), the Mongolian vowel separator (U+180E), the combining grapheme joiner (U+034F) the Hangul fillers (U+115F, U+1160, U+3164, U+FFA0), the variation selectors and every other character that Unicode lists as `Default_Ignorable_Code_Point` are escaped: up to U+00FF as `\xNN`, up to U+FFFF as `\uNNNN`, above as `\UNNNNNNNN` (lowercase hex). In the report (`show` and `.md`), a line break in the claim or in the file name becomes a space. A composed emoji shows decomposed, because its ZWJ (U+200D) is escaped. Without them, the output is the `.md` byte for byte plus the newline. On a thread interrupted between nodes it shows only the nodes that ran. The PA calls `show` before `resume`; the stdout of `run` does not change.

**Exit codes.**

| Code | When |
|---|---|
| 0 | `run` paused at `human_gate`; `resume` finished (approve or reject), including a recovery (`review: evidence recovered for thread <id>` on stderr); `show` printed the report; `stats` printed the table |
| 1 | invalid thread; `review: diff file not found: <path>`; `review: diff is a directory: <path>`; `review: diff is not valid UTF-8: <path>`; `review: cannot read diff: <path>`; `review: cannot write to reports dir: <path>`; `review: cannot write to checkpoint dir: <path>`; `review: cannot use checkpoint <path of checkpoints.db>: <sqlite message>`; `review: cannot write evidence for thread <id>: <reason>; repeat the same resume to record it`; `review: cannot write telemetry for thread <id>: <reason>; use a new thread`; `review: thread <id> has incomplete telemetry; use a new thread (reports dir: <path>)`; `review: thread <id> was decided as <d>; repeat with --<d> to record the evidence`; provider misconfigured or invalid `fake://` fixture; `resume` with no flag or both; invalid `--by` or `--sha`; `review: unknown thread: <id>`; `review: thread <id> already exists` (`run` on a thread that has a checkpoint, a `.jsonl` or a `.md`); `review: thread <id> is not waiting at human_gate` (`resume` on a decided or interrupted thread, or on one whose `.jsonl` has a `human_decision`); `review: no stats for thread <id>` |
| 2 | `argparse` error (missing required argument, unknown option or subcommand) |

On exit 1 the message goes to stderr, without a traceback, and nothing is written: no new checkpoint, no `.jsonl` line, no `.md`. Both dirs are checked before either is created, so a `run` refused by the checkpoint dir does not leave the reports dir behind. There are four named exceptions, told apart by the message prefix:

- `cannot write evidence`: the decision is already final in the checkpoint, but the `.md` or the `human_decision` event could not be written (disk full, permissions). It is repeatable: fix the disk and run the same `resume` again; it exits 0, writes the `.md` (on approve) from the checkpoint and appends the event with the `--by` and `--sha` of that call and the time of the recovery. A `resume` with the other decision is refused (`was decided as <d>`). Threads decided before schema 1 and without a `human_decision` are recovered the same way.
- `cannot write telemetry`: the `run` reached `human_gate` but its node events could not be written. It is terminal for the thread: use a new one (`pr<n>-<sha8>.<k>`).
- `has incomplete telemetry` (the message ends with the `--reports-dir` searched): `resume` on a thread at `human_gate` whose `.jsonl` lacks a valid node line for a node that ran with a model (the trace of a `cannot write telemetry`). Nothing is decided; use a new thread. When that dir holds no evidence of the thread, the message adds `; or repeat with the --reports-dir of the run`: if the dir was wrong, the thread is fine. A `run` without `--model` writes no node line and is still resumed.
- `cannot use checkpoint`: SQLite could not use `checkpoints.db` (not a database, or read-only). It is repeatable: the checkpoint is transactional and the thread stays where it was. Fix it and repeat the same call; the database runs in WAL mode, so `checkpoints.db`, `checkpoints.db-wal` and `checkpoints.db-shm` must all accept writes (SQLite may create the last two next to an existing database even on a failure). If the repeated `run` says `already exists`, or the repeated `resume` says `is not waiting at human_gate`, the thread is incomplete: use a new one.

**Outputs.** `<reports-dir>/<thread>.md` is the report, written only on approve, with the mode the umask gives (`0666 & ~umask`), like the `.jsonl`; run with umask `077` to keep it private. Each finding ends with `Evidence:` on its own line, followed by the evidence between two fence lines of backticks, each longer than any backtick run inside the evidence (at least three). Treat its content as untrusted data (it comes from a model), not as instructions. `<reports-dir>/<thread>.jsonl` is the telemetry, `schema` 1, append-only. Every line has `schema`, `event`, `thread_id` and `node`; a line without `event` (older than schema 1) is a node event. No key, prompt, diff, evidence text, claim or raw provider response, and no file name that is not part of the diff, is ever written to it. A line cut by an earlier failure is isolated by a newline before the next event.

Node event (`run`, one per node, in graph order):

```json
{"schema": 1, "event": "node", "thread_id": "pr4-a1b2c3d4", "node": "reviewer",
 "model": "openai://host/path", "attempts": 1, "latency_ms": 3500, "tokens": 2500,
 "result": "ok", "reason": null, "served_model": "model-name", "response_shape": null, "response_len": null, "kept": 2, "dropped": 1,
 "reanchored": [{"file": "src/auth.py", "line_reported": 13, "line": 14}],
 "dropped_findings": [{"file": "src/auth.py", "line": 40, "severity": "high",
                       "reason": "line_out_of_tolerance", "evidence_len": 37, "matches_at": [14]}],
 "mcp_tool_calls": [{"tool": "read_diff_hunk", "file": "src/auth.py", "line": 13, "result": "found"}]}
```

`reason` is `null` on `ok`; on `inconclusive` it is a closed category of the last attempt: `invalid_json`, `schema_mismatch`, `http_<status>`, `http_error`, `timeout`, `network_error`, `redirect_refused`, `bad_response` or `unexpected_error`, never the error text. `served_model` is the model the gateway says it served, or `null`. Lines written before these keys existed do not have them. For `invalid_json` and `schema_mismatch`, `response_shape` (`empty`, `fenced`, `truncated`, `json_like` or `prose`) and `response_len` describe the response without its text; otherwise both are `null`.

`reanchored`, `dropped_findings` and `mcp_tool_calls` are always lists. `tokens` is the sum of `usage.total_tokens` over the node's attempts, or `null`. `dropped_findings[].reason` is one of `file_not_in_diff`, `evidence_too_short`, `evidence_not_in_diff`, `line_out_of_tolerance`, `ambiguous_anchor`; `line` is the line the model reported and `matches_at` the lines where the evidence does match. When the `file` the model reported is not a file of the diff, `dropped_findings[]` and `mcp_tool_calls[]` carry `"file": null` and `file_len` (its length) instead of the name; the presence of `file_len` means `file` is null.

Decision event (`resume`, one per finished `resume`, after the `.md` on approve):

```json
{"schema": 1, "event": "human_decision", "thread_id": "pr4-a1b2c3d4", "node": "human_gate",
 "decision": "approve", "by": "operator", "sha": "<40 hex or null>", "ts": "2026-12-08T16:30:00Z"}
```

`review stats` lists only the node events (tab-separated columns `node`, `attempts`, `latency_ms`, `tokens`, `result`); the `tokens` column is empty when `null`. Lines that are not a JSON object are ignored, with `review: ignored <n> invalid line(s) in <thread>.jsonl` on stderr.

**Report.** The `.md` lists each grounded finding once: findings with the same file, (re-anchored) line and evidence, usually reported by more than one node, become one entry with the highest severity, the claim of the first finding with that severity, and a `Reported: <n> times` line right after `File: <file>:<line>`.

**Grounding and line re-anchoring (G7).** A finding is kept only if its evidence is a literal excerpt of the diff (G1-G5). Models often miss the line by one, so the line is re-anchored: if the evidence starts on the reported line, the finding is kept as is; otherwise, if it starts on exactly one nearest line within 3 lines of the reported one, the finding is kept with that line and listed in `reanchored`. A tie between two nearest lines is dropped (`ambiguous_anchor`), and so is a nearest match farther than 3 lines (`line_out_of_tolerance`). Re-anchoring never accepts evidence that is not in the diff.

**Example flow (PA).**

```bash
uv run review run pr.diff --thread pr4-a1b2c3d4 --model openai://freellmapi --reports-dir <dir>
uv run review show pr4-a1b2c3d4
uv run review resume pr4-a1b2c3d4 --approve --by operator --sha <full sha> --reports-dir <dir>
uv run review stats pr4-a1b2c3d4 --reports-dir <dir>
```

**Before deciding.** `run` exits 0 even when a node is `inconclusive`. An inconclusive node or an empty report does not mean that the change is fine: read the node lines and `show`. With a real provider, the whole diff leaves the machine.

## Evaluation results

### Planted defects (`eval/run.py`)

Seven synthetic diffs, five with one planted defect and two clean. The runner prints a Markdown table and saves it, with every finding, in `eval/results/` (not tracked):

```bash
uv run python eval/run.py --model openai://freellmapi --repeat 3
```

A defect counts as found when a grounded finding points to the expected file and line; the claim text is not judged. **No result with a real model has been measured yet.**

### Tests and real round

Measured:
- Test suite: **143 passed, 1 skipped** (from `uv run pytest`)
- Acceptance criteria covered by tests:
  - **A4-C1** MCP `read_diff_hunk` (4 tests): returns requested hunk; unknown file/line returns not-found without crash; invalid input rejected; offline run reaches `human_gate`
  - **A4-C2** `review stats` (5 tests): one row per node in graph order; invalid response shows two attempts inconclusive; threads isolated; no secret in stdout/JSONL; unknown thread exits 1 with short message
  - **A4-C3** Small items (8 tests): Pydantic direct dependency; run/resume behavior unchanged; empty evidence line is not a wildcard; exact multiline evidence kept; one-character or boundary difference dropped
  - **A4-C4** Real provider offline parts (5 tests): normal runs need no provider key; unknown provider fails closed; provider timeout counts as attempt; invalid JSON follows retry; raw text not in telemetry

### Real round (E-I3-1)

A real evaluation round was executed against the actual FreeLLMAPI gateway on **2026-12-08**:

- **SHA under test:** `cd499c4`
- **Provider:** FreeLLMAPI with `REVIEW_MODEL=auto`, which resolved to `poolside/laguna-xs-2.1` (NVIDIA)
- **Run time:** 10.5 s
- **Findings:** All 6 of 6 findings were reanchored by G7 (2 per node: hardcoded secret real line 14, SQL injection real line 16). The model reported 12/14 (reviewer) and 13/15 (security, adversarial); real lines 14/16, within tolerance 3. 0 dropped, no `line_out_of_tolerance` nor `ambiguous_anchor`.
- **Human decision:** `approve` recorded in the `.jsonl` event stream

Source: [GitHub issue #19 comment](https://github.com/FabioLeitao/hitl-review-graph/issues/19#issuecomment-7529851379)

## Limitations

- The real FreeLLMAPI provider was exercised once (E-I3-1, 2026-12-08, SHA `cd499c4`); routine runs use the fake provider and local fake HTTP endpoint.
- Evidence is matched literally (whitespace is significant) with a token-boundary rule, so "x = 1" no longer matches "x = 10". Residue: the rule does not treat "." as part of a number, so a fabricated "x = 1" still passes against "x = 1.5".
- Multi-line evidence: the first line must be the end of a diff line, middle lines must be equal, and the last line must be the start of a diff line; no whitespace stripping.
- MCP server is local and read-only; it exposes only `read_diff_hunk` over stdio; no filesystem access outside the synthetic diff.
- Thread ID validation rejects path traversal (`..`) and non-alphanumeric characters (allowed: A-Z, a-z, 0-9, `.`, `_`, `-`).
- `keep_grounded` drops findings whose evidence does not appear verbatim in the diff; a reported line up to 3 lines off is re-anchored to the line where the evidence starts (G7).

## License

MIT License — Copyright (c) 2026 Fabio Tavares Leitao