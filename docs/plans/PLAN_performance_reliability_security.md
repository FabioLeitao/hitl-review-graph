# EPIC: Performance, Reliability, Security, and SDK Compatibility

<!-- plans-hub-summary: NFKC path validation, configurable timeouts and SDK minimums delivered; benchmarks, rate limiting and real-model evaluation pending. -->

## Delivered

- [x] NFKC path validation in the MCP tool, as defense in depth (ADR-045)
- [x] Configurable timeouts: `REVIEW_MCP_TIMEOUT`, `REVIEW_API_TIMEOUT`
- [x] Tests for path validation and timeouts (`tests/test_epic_68.py`)
- [x] Tests for SDK imports and declared minimum versions (`tests/test_sdk_verification.py`)

## Not delivered

- [ ] Large diff benchmark in the repository (target: more than 100k lines in under 1s)
- [ ] Rate limiting
- [ ] Review of token exposure in logs
- [ ] Extra edge case tests for `_match_at`
- [ ] Review quality measured with a real model (`eval/` is empty)
- [ ] orjson advisories, waiting for a patched release (#69)
