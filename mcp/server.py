"""
AutoHeal MCP Server.

Creates the shared FastMCP server instance and registers all AutoHeal
tool modules.
"""

# ruff: noqa: E402
from __future__ import annotations

from pathlib import Path

import mcp

local_mcp_path = Path(__file__).parent.resolve()
if str(local_mcp_path) not in mcp.__path__:
    mcp.__path__.insert(0, str(local_mcp_path))

from mcp.server.fastmcp import FastMCP

mcp: FastMCP = FastMCP(  # type: ignore[no-redef]
    name="AutoHeal",
    instructions=(
        "AutoHeal provides incident management, log inspection and "
        "autonomous software repair capabilities."
    ),
)

# Import tool modules after the shared server exists.
from mcp.tools import (
    incident,  # noqa: E402,F401
    logs,  # noqa: E402,F401
    workflow,  # noqa: E402,F401
)

__all__ = ["mcp", "incident", "logs", "workflow"]


def main() -> None:
    """Start the MCP server."""

    mcp.run()  # type: ignore[attr-defined]


if __name__ == "__main__":
    main()