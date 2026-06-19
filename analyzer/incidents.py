"""
Incident management service.

This module contains all business logic related to incidents.

Responsibilities:
- Generate incident IDs.
- Detect duplicate fingerprints.
- Create incidents.
- Retrieve incidents.
- List pending incidents.
- Increment attempts.
- Update incident status.
- Persist branch name and Pull Request URL.

This module is the only place that contains incident-related SQL.
"""

from __future__ import annotations

import json
import sqlite3
from datetime import UTC, datetime

from database import Database
from exceptions import (
    DatabaseError,
    DuplicateIncidentError,
    IncidentNotFoundError,
)
from models import Incident, IncidentStatus


class IncidentService:
    """
    Service responsible for incident lifecycle management.
    """

    def __init__(
        self,
        database: Database,
    ) -> None:
        self._database = database

    def create_incident(
        self,
        fingerprint: str,
        error_type: str,
        error_message: str | None = None,
        stack_trace: list[str] | None = None,
        log_context: list[str] | None = None,
    ) -> Incident:
        """
        Create a new incident.

        Raises
        ------
        DuplicateIncidentError
            If an unresolved incident already exists for the fingerprint.
        """

        existing = self.get_by_fingerprint(fingerprint)

        if existing is not None:
            raise DuplicateIncidentError(
                f"Incident already exists for fingerprint '{fingerprint}'."
            )

        incident_id = self._next_incident_id()

        now = datetime.now(UTC)

        stack_trace_str = json.dumps(stack_trace) if stack_trace is not None else None
        log_context_str = json.dumps(log_context) if log_context is not None else None

        self._database.execute(
            """
            INSERT INTO incidents (
                incident_id,
                fingerprint,
                error_type,
                error_message,
                stack_trace,
                log_context,
                status,
                attempts,
                branch_name,
                pr_url,
                created_at,
                updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                incident_id,
                fingerprint,
                error_type,
                error_message,
                stack_trace_str,
                log_context_str,
                IncidentStatus.NEW.value,
                0,
                None,
                None,
                now.isoformat(),
                now.isoformat(),
            ),
        )

        incident = self.get_incident(incident_id)

        if incident is None:
            raise DatabaseError(
                "Failed to retrieve newly created incident."
            )

        return incident

    def get_incident(
        self,
        incident_id: str,
    ) -> Incident | None:
        """
        Retrieve an incident by its incident ID.
        """

        row = self._database.fetch_one(
            """
            SELECT *
            FROM incidents
            WHERE incident_id = ?
            """,
            (incident_id,),
        )

        if row is None:
            return None

        return self._row_to_model(row)

    def get_by_fingerprint(
        self,
        fingerprint: str,
    ) -> Incident | None:
        """
        Retrieve an unresolved incident by fingerprint.
        """

        row = self._database.fetch_one(
            """
            SELECT *
            FROM incidents
            WHERE fingerprint = ?
            LIMIT 1
            """,
            (fingerprint,),
        )

        if row is None:
            return None

        return self._row_to_model(row)

    def list_pending_incidents(
        self,
    ) -> list[Incident]:
        """
        Return all incidents awaiting processing.
        """

        rows = self._database.fetch_all(
            """
            SELECT *
            FROM incidents
            WHERE status = ?
            ORDER BY created_at ASC
            """,
            (IncidentStatus.NEW.value,),
        )

        return [
            self._row_to_model(row)
            for row in rows
        ]

    def update_incident(
        self,
        incident_id: str,
        *,
        status: IncidentStatus | None = None,
        branch_name: str | None = None,
        pr_url: str | None = None,
    ) -> Incident:
        """
        Update an incident.
        """

        incident = self.get_incident(incident_id)

        if incident is None:
            raise IncidentNotFoundError(
                f"Incident '{incident_id}' not found."
            )

        updated_status = (
            status.value if status else incident.status
        )

        updated_branch = (
            branch_name
            if branch_name is not None
            else incident.branch_name
        )

        updated_pr = (
            pr_url
            if pr_url is not None
            else incident.pr_url
        )

        self._database.execute(
            """
            UPDATE incidents
            SET
                status = ?,
                branch_name = ?,
                pr_url = ?,
                updated_at = ?
            WHERE incident_id = ?
            """,
            (
                updated_status,
                updated_branch,
                updated_pr,
                datetime.now(UTC).isoformat(),
                incident_id,
            ),
        )

        updated = self.get_incident(incident_id)

        if updated is None:
            raise DatabaseError(
                "Failed to retrieve updated incident."
            )

        return updated

    def mark_attempt(
        self,
        incident_id: str,
    ) -> Incident:
        """
        Increment the attempt count for an incident.
        """

        incident = self.get_incident(incident_id)

        if incident is None:
            raise IncidentNotFoundError(
                f"Incident '{incident_id}' not found."
            )

        self._database.execute(
            """
            UPDATE incidents
            SET
                attempts = attempts + 1,
                updated_at = ?
            WHERE incident_id = ?
            """,
            (
                datetime.now(UTC).isoformat(),
                incident_id,
            ),
        )

        updated = self.get_incident(incident_id)

        if updated is None:
            raise DatabaseError(
                "Failed to retrieve updated incident."
            )

        return updated

    def _next_incident_id(self) -> str:
        """
        Generate the next incident identifier.
        """

        row = self._database.fetch_one(
            """
            SELECT incident_id
            FROM incidents
            ORDER BY id DESC
            LIMIT 1
            """
        )

        if row is None:
            return "INC-0001"

        current = str(row["incident_id"])

        number = int(current.removeprefix("INC-"))

        return f"INC-{number + 1:04d}"

    @staticmethod
    def _row_to_model(
        row: sqlite3.Row,
    ) -> Incident:
        """
        Convert a SQLite row into an Incident model.
        """

        stack_trace = None
        if row["stack_trace"] is not None:
            try:
                stack_trace = json.loads(row["stack_trace"])
            except Exception:
                pass

        log_context = None
        if row["log_context"] is not None:
            try:
                log_context = json.loads(row["log_context"])
            except Exception:
                pass

        return Incident(
            incident_id=row["incident_id"],
            fingerprint=row["fingerprint"],
            error_type=row["error_type"],
            error_message=row["error_message"],
            stack_trace=stack_trace,
            log_context=log_context,
            status=IncidentStatus(row["status"]),
            attempts=row["attempts"],
            branch_name=row["branch_name"],
            pr_url=row["pr_url"],
            created_at=datetime.fromisoformat(
                row["created_at"]
            ),
            updated_at=datetime.fromisoformat(
                row["updated_at"]
            ),
        )