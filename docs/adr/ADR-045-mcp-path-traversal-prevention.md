<!-- ADR-045: MCP Server Path Traversal Prevention with Unicode Normalization -->
<xsd:documentation xmlns:xsd="http://www.w3.org/2001/XMLSchema">
  <xsd:all>
    <xsd:documentation>
      <xsd:text>Prevent path traversal attacks in MCP server by normalizing file paths with Unicode NFKC normalization before validation.</xsd:text>
    </xsd:documentation>
  </xsd:all>
</xsd:documentation>

## Context

The MCP server was vulnerable to path traversal attacks where malicious actors could use Unicode normalization bypasses to access files outside the synthetic diff context. This could lead to unauthorized file access and potential data exfiltration.

## Decision

To prevent path traversal attacks in the MCP server:

1. **Normalize all file paths using Unicode NFKC normalization** before validation
2. **Reject absolute paths and path traversal patterns** (`..`) after normalization
3. **Maintain backward compatibility** with existing valid path handling

## Changes

### File: `src/review_graph/mcp_server.py`

Modified the path validation logic in `call_tool()` method:

```python
# Security: reject absolute paths and path traversal that could escape the synthetic diff context
# Normalize with NFKC to catch Unicode bypass attempts (full-width chars, etc.)
normalized = unicodedata.normalize("NFKC", file)
if normalized.startswith("/") or ".." in normalized:
    raise McpError(ErrorData(code=-32602, message="Invalid input: file path not allowed"))
```

### File: `src/review_graph/nodes/common.py`

Added configurable MCP timeout:

```python
# Default MCP timeout in seconds, configurable via REVIEW_MCP_TIMEOUT env var
MCP_TIMEOUT = float(os.environ.get("REVIEW_MCP_TIMEOUT", "30.0"))
```

Modified the timeout in `_call_mcp_read_diff_hunk()`:

```python
# Security: reject absolute paths and path traversal that could escape the synthetic diff context
# Normalize with NFKC to catch Unicode bypass attempts (full-width chars, etc.)
normalized = unicodedata.normalize("NFKC", file)
if normalized.startswith("/") or ".." in normalized:
    raise McpError(ErrorData(code=-32602, message="Invalid input: file path not allowed"))

# ...

result = await asyncio.wait_for(
    session.call_tool("read_diff_hunk", {"file": file, "line": line}),
    timeout=MCP_TIMEOUT,
)
```

## Consequences

### Positive

- **Security**: Prevents path traversal attacks using Unicode normalization bypasses
- **Configurability**: MCP timeout can be adjusted via environment variable for different environments
- **Compatibility**: Maintains all existing functionality for valid paths
- **Robustness**: Handles various Unicode encodings and full-width character attacks

### Negative

- **Slight Performance Impact**: Unicode normalization adds minimal overhead
- **Environment Dependency**: Timeout behavior becomes environment-dependent
- **Documentation**: Requires developers to be aware of the new environment variable

## Implementation Notes

1. **NFKC Normalization**: Used instead of NFC/NFD because NFKC decomposes compatibility characters and removes spacing, making it more robust against various bypass attempts
2. **Timeout Configuration**: Default 30 seconds, can be overridden via `REVIEW_MCP_TIMEOUT` environment variable
3. **Backward Compatibility**: All existing valid paths continue to work unchanged
4. **Testing**: Added comprehensive test cases for various path traversal attempts

## References

- ADR-011: Msgpack allowlist
- ADR-019: Control character escaping
- ADR-024: Error handling requirements
- docs/desenho/I5.md: Error handling requirements