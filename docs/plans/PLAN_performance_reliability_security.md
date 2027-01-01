# EPIC: Performance, Reliability, Security, and Integration Improvements

## Summary
<!-- plans-hub-summary -->
This EPIC addresses critical issues in performance (large diff parsing), reliability (MCP timeout handling), security (MCP server path traversal, token exposure), test coverage (edge cases), and SDK compatibility (langgraph, langchain, mcp versions). The work is organized as focused commits for clean review.

## Objectives
- **Performance**: Optimize diff parsing for files >100MB, add benchmarks
- **Reliability**: Configurable timeouts, proper error categorization, retry logic
- **Security**: Fix path traversal in MCP server, add rate limiting, protect tokens in logs
- **Test Coverage**: Add edge case tests for `_match_at`, `read_diff_hunk`, timeout scenarios
- **SDK Compatibility**: Verify and pin compatible versions of langgraph, langchain, mcp

## Commits (ordered by dependency)

### Commit 1: chore: pin SDK versions for compatibility verification
Verify langgraph>=0.2.0, langchain-core>=0.3.0, mcp>=1.30 work correctly

### Commit 2: fix: prevent path traversal in MCP server with Unicode normalization
Reject `..`, absolute paths, and Unicode-normalized variants (NFC/NFD attacks)

### Commit 3: feat: add configurable timeouts for MCP calls
Make timeout configurable via environment variable, add proper error categorization

### Commit 4: test: add edge case tests for Diff parsing performance
Large diff benchmarks, `_match_at` edge cases, timeout scenarios

### Commit 5: doc: update ADR index with new decisions
Record security and timeout decisions in ADRs

## Acceptance Criteria
- [ ] All existing tests pass (`check-all.sh`)
- [ ] Large diff (>100k lines) parses in <1s
- [ ] MCP calls timeout gracefully with specific error type
- [ ] No path traversal possible in MCP server
- [x] ADRs properly documented

## Risks
- Changing timeout defaults may affect existing workflows
- Security fixes may reject valid edge cases

## References
- ADR-008: Architecture base
- ADR-011: Msgpack allowlist
- ADR-019: Control character escaping
- docs/desenho/I5.md: Error handling requirements