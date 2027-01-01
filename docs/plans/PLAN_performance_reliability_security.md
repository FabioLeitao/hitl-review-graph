# EPIC: Performance, Reliability, Security, and SDK Compatibility

<!-- plans-hub-summary: Path validation, timeouts, diff parser, follow-ups of I4 to I6 and the evaluation runner delivered; real-model result, rate limiting and the orjson fix pending. -->

## Delivered

- [x] NFKC path validation and a deadline over the whole MCP session (ADR-026)
- [x] Configurable timeouts: `REVIEW_MCP_TIMEOUT`, `REVIEW_API_TIMEOUT`
- [x] Diff parser driven by the hunk counts, shared with the MCP server (ADR-028)
- [x] Follow-ups #8, #18, #57, #61, #64, #65 and #67
- [x] Evaluation runner with 5 planted defects and 2 clean diffs (ADR-029)
- [x] Tests for SDK imports and declared minimum versions

## Not delivered

- [ ] Measured result of `eval/run.py` with a real model (run by the operator)
- [ ] Large diff benchmark in the repository
- [ ] Rate limiting
- [ ] orjson advisories, waiting for a patched release (#69)
