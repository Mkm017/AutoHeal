"""
Shared domain models used throughout AutoHeal AI.

These models define the contracts exchanged between the analyzer,
orchestrator, MCP server, and launcher.
"""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field


class IncidentStatus(StrEnum):
    """Supported incident lifecycle states."""

    NEW = "NEW"
    PR_OPEN = "PR_OPEN"
    FAILED = "FAILED"


class Incident(BaseModel):
    """
    Represents an incident tracked by AutoHeal AI.
    """

    incident_id: str

    fingerprint: str

    error_type: str

    error_message: str | None = None

    stack_trace: list[str] | None = None

    log_context: list[str] | None = None

    status: IncidentStatus = IncidentStatus.NEW

    attempts: int = Field(
        default=0,
        ge=0,
    )

    branch_name: str | None = None

    pr_url: str | None = None

    created_at: datetime

    updated_at: datetime

    model_config = ConfigDict(
        frozen=True,
        use_enum_values=True,
    )


class ParsedError(BaseModel):
    """
    Structured runtime error extracted from an application log.
    """

    timestamp: str | None = None

    error_type: str

    message: str

    stack_trace: list[str]

    log_context: list[str]

    source_file: str | None = None

    source_line: int | None = None

    raw_error: str

    model_config = ConfigDict(
        frozen=True,
    )


class ContextPackage(BaseModel):
    """
    Context supplied to the Antigravity Agent.
    """

    incident: Incident

    error: ParsedError

    repository_path: str

    default_branch: str

    model_config = ConfigDict(
        frozen=True,
    )