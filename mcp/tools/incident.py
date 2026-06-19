"""
Incident management MCP tools.
"""

from __future__ import annotations

from typing import Any

from mcp.server.fastmcp import FastMCP

from analyzer.incidents import IncidentService
from database import Database
from exceptions import DuplicateIncidentError, IncidentNotFoundError
from mcp.server import mcp as _mcp
from models import IncidentStatus

mcp: FastMCP = _mcp  # type: ignore[assignment]


def _service() -> IncidentService:
    """
    Return an IncidentService instance.
    """

    database = Database()
    database.initialize()

    return IncidentService(database)


@mcp.tool()
def create_incident(
    fingerprint: str,
    error_type: str,
) -> dict[str, Any]:
    """
    Create a new incident.

    Args:
        fingerprint: Runtime error fingerprint.
        error_type: Runtime error type.

    Returns:
        Newly created incident.
    """

    try:
        incident = _service().create_incident(
            fingerprint=fingerprint,
            error_type=error_type,
        )

    except DuplicateIncidentError as exc:
        return {
            "success": False,
            "message": str(exc),
        }

    return {
        "success": True,
        "incident": incident.model_dump(mode="json"),
    }


@mcp.tool()
def get_incident(
    incident_id: str,
) -> dict[str, Any]:
    """
    Retrieve an incident.

    Args:
        incident_id: Incident identifier.

    Returns:
        Incident information.
    """

    incident = _service().get_incident(incident_id)

    if incident is None:
        raise IncidentNotFoundError(
            f"Incident '{incident_id}' not found."
        )

    return incident.model_dump(mode="json")


@mcp.tool()
def list_pending_incidents() -> list[dict[str, Any]]:
    """
    Return all NEW incidents.
    """

    incidents = _service().list_pending_incidents()

    return [
        incident.model_dump(mode="json")
        for incident in incidents
    ]


@mcp.tool()
def update_incident(
    incident_id: str,
    status: str | None = None,
    branch_name: str | None = None,
    pr_url: str | None = None,
) -> dict[str, Any]:
    """
    Update an incident.
    """

    incident = _service().update_incident(
        incident_id=incident_id,
        status=IncidentStatus(status)
        if status is not None
        else None,
        branch_name=branch_name,
        pr_url=pr_url,
    )

    return incident.model_dump(mode="json")


@mcp.tool()
def mark_attempt(
    incident_id: str,
) -> dict[str, Any]:
    """
    Increment the attempt counter.
    """

    incident = _service().mark_attempt(
        incident_id,
    )

    return incident.model_dump(mode="json")