"""
Log inspection MCP tools.
"""

from __future__ import annotations

from typing import Any

from mcp.server.fastmcp import FastMCP

from analyzer.log_reader import LogReader
from analyzer.parser import LogParser
from mcp.server import mcp as _mcp

mcp: FastMCP = _mcp  # type: ignore[assignment]


def _reader() -> LogReader:
    """
    Create a LogReader instance.
    """

    return LogReader()


def _parser() -> LogParser:
    """
    Create a LogParser instance.
    """

    return LogParser()


@mcp.tool()
def read_new_errors() -> list[dict[str, Any]]:
    """
    Read and parse newly appended runtime errors from the application log.

    Returns:
        List of parsed runtime errors.
    """

    lines = _reader().read_new_lines()

    if not lines:
        return []

    errors = _parser().parse(lines)

    return [
        error.model_dump(mode="json")
        for error in errors
    ]


@mcp.tool()
def read_log_context(
    incident_id: str,
    before_lines: int = 20,
    after_lines: int = 20,
) -> dict[str, Any]:
    """
    Return log context for an incident.

    Args:
        incident_id:
            Incident identifier.

        before_lines:
            Number of log lines before the error.

        after_lines:
            Number of log lines after the error.

    Returns:
        Parsed incident log context.
    """

    # Import locally to avoid circular imports.
    from analyzer.incidents import IncidentService
    from database import Database

    database = Database()
    database.initialize()

    service = IncidentService(database)

    incident = service.get_incident(incident_id)

    if incident is None:
        raise ValueError(
            f"Incident '{incident_id}' was not found."
        )

    # Return the stored snapshot from the database if available
    if incident.stack_trace is not None or incident.log_context is not None:
        return {
            "incident_id": incident_id,
            "error_type": incident.error_type,
            "message": incident.error_message or "",
            "source_file": None,
            "source_line": None,
            "stack_trace": incident.stack_trace or [],
            "context": (incident.log_context or [])[-before_lines:],
        }

    lines = _reader().read_new_lines()

    if not lines:
        return {
            "incident_id": incident_id,
            "context": [],
        }

    parser = _parser()

    parsed_errors = parser.parse(lines)

    for error in parsed_errors:
        if (
            error.error_type == incident.error_type
            and error.source_file
        ):
            return {
                "incident_id": incident_id,
                "error_type": error.error_type,
                "message": error.message,
                "source_file": error.source_file,
                "source_line": error.source_line,
                "stack_trace": error.stack_trace,
                "context": error.log_context[
                    -before_lines:
                ],
            }

    return {
        "incident_id": incident_id,
        "context": [],
    }