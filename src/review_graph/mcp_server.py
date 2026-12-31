"""MCP server exposing read_diff_hunk tool for the review graph."""

from __future__ import annotations

import argparse
import sys
import unicodedata
from pathlib import Path

from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.shared.exceptions import McpError
from mcp.types import ErrorData, TextContent, Tool

# Global diff content loaded from the synthetic diff file
_diff_content: str = ""
_file_hunks: dict[str, list[tuple[int, str]]] = {}


def parse_diff(content: str) -> dict[str, list[tuple[int, str]]]:
    """Parse diff into file -> list of (line_number, line_content)."""
    import re

    hunks: dict[str, list[tuple[int, str]]] = {}
    current_file: str | None = None
    current_line = 0

    for line in content.splitlines(keepends=True):
        if line.startswith("+++ ") and not line.startswith("+++ /dev/null"):
            current_file = line[4:].strip()
            if current_file.startswith("b/"):
                current_file = current_file[2:]
            hunks[current_file] = []
            current_line = 0
        elif line.startswith("@@ "):
            match = re.match(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,\d+)? @@", line)
            if match and current_file:
                current_line = int(match.group(1))
        elif current_file and not line.startswith(("--- ", "+++ ")):
            if line.startswith(("+", " ")):
                hunks[current_file].append((current_line, line[1:].rstrip("\n")))
                current_line += 1

    return hunks


def read_diff_hunk(file: str, line: int) -> str | None:
    """Read a specific hunk from the diff.

    Args:
        file: The file path to read from.
        line: The line number to read (1-indexed).

    Returns:
        The line content at that file and line, or None if not found.
    """
    if file not in _file_hunks:
        return None

    for line_num, line_content in _file_hunks[file]:
        if line_num == line:
            return line_content

    return None


def main() -> int:
    """Main entry point for the MCP server."""
    parser = argparse.ArgumentParser(prog="mcp_server", description="MCP server for read_diff_hunk")
    parser.add_argument("--diff", required=True, help="Path to the synthetic diff file")
    args = parser.parse_args()

    global _diff_content, _file_hunks

    try:
        _diff_content = Path(args.diff).read_text()
    except FileNotFoundError:
        sys.stderr.write(f"Diff file not found: {args.diff}\n")
        return 1
    except OSError as exc:
        sys.stderr.write(f"Failed to read diff file: {exc}\n")
        return 1

    _file_hunks = parse_diff(_diff_content)

    server = Server("read_diff_hunk_server")

    @server.list_tools()
    async def list_tools() -> list[Tool]:
        return [
            Tool(
                name="read_diff_hunk",
                description="Read a specific hunk from the diff for a given file and line",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "file": {"type": "string", "description": "The file path to read from"},
                        "line": {
                            "type": "integer",
                            "description": "The line number to read (1-indexed)",
                        },
                    },
                    "required": ["file", "line"],
                },
            )
        ]

    @server.call_tool()
    async def call_tool(name: str, arguments: dict) -> list[TextContent]:
        if name != "read_diff_hunk":
            raise McpError(ErrorData(code=-32601, message=f"Unknown tool: {name}"))

        file = arguments.get("file")
        line = arguments.get("line")

        # Validate input
        if not file or not isinstance(file, str):
            raise McpError(
                ErrorData(code=-32602, message="Invalid input: file must be a non-empty string")
            )
        if not isinstance(line, int) or line <= 0:
            raise McpError(
                ErrorData(code=-32602, message="Invalid input: line must be a positive integer")
            )

        # Security: reject absolute paths and path traversal that could escape the synthetic diff context
        # Normalize with NFKC to catch Unicode bypass attempts (full-width chars, etc.)
        normalized = unicodedata.normalize("NFKC", file)
        if normalized.startswith("/") or ".." in normalized:
            raise McpError(ErrorData(code=-32602, message="Invalid input: file path not allowed"))

        result = read_diff_hunk(file, line)
        if result is None:
            return [TextContent(type="text", text="")]
        return [TextContent(type="text", text=result)]

    async def run():
        async with stdio_server() as (read, write):
            await server.run(
                read,
                write,
                server.create_initialization_options(),
            )

    import asyncio

    asyncio.run(run())
    return 0


if __name__ == "__main__":
    sys.exit(main())
