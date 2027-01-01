# ADR-045: MCP path validation with NFKC and configurable timeouts

Corrected after PR #68: the first version described an exploitable path traversal and tests that did not exist.

## Context

The `read_diff_hunk` tool receives a `file` name from the model. The server uses it only as a key in the in-memory index of the diff. It never opens that path, so no file outside the diff was reachable through it. The tool already rejected absolute paths and `..`, but not their Unicode compatibility variants.

The MCP call timeout was fixed at 30 seconds, and the provider timeout could not be set from the environment.

## Decision

1. Normalize `file` with NFKC before the existing check for a leading `/` or any `..`. This is defense in depth, in case the tool ever reads from disk.
2. Read the MCP call timeout from `REVIEW_MCP_TIMEOUT` (default 30 seconds, read at import time).
3. Read the OpenAI-compatible provider timeout from `REVIEW_API_TIMEOUT` (default 60 seconds, read when the provider is loaded).

## Consequences

- Full-width and two-dot-leader variants are rejected.
- NFKC does not remove zero-width characters. A name such as `.<U+200B>./x` passes the check and finds nothing in the index.
- The check must be redesigned (resolve the path and confirm containment) before the tool opens any file by name.
- Any name containing `..` is rejected, including a legitimate one such as `a..b`.
- A non-numeric timeout value raises `ValueError`.

## References

- `tests/test_epic_68.py`
- `src/review_graph/mcp_server.py`, `src/review_graph/nodes/common.py`, `src/review_graph/model.py`
