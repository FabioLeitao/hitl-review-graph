"""Tools for the review graph - MCP server adapter."""



def read_diff_hunk(file: str, line: int) -> str | None:
    """Read a specific hunk from the diff.

    Args:
        file: The file path to read from.
        line: The line number to read.

    Returns:
        The line content at that file and line, or None if not found.
    """
    # This function would be implemented as an MCP tool
    # For now, it's a placeholder
    raise NotImplementedError("MCP server integration not yet implemented")
