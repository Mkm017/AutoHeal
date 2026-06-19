"""
AutoHeal workflow.

Coordinates the complete autonomous incident resolution workflow.

Responsibilities:
- Read newly appended log entries.
- Parse runtime errors.
- Generate fingerprints.
- Ignore duplicate incidents.
- Create new incidents.
- Build agent context.
- Launch the Antigravity Agent.
- Retry failed executions once.
- Update incident state.

The workflow performs no AI reasoning.
"""

from __future__ import annotations

from typing import Any

from analyzer.fingerprint import FingerprintGenerator
from analyzer.incidents import IncidentService
from analyzer.log_reader import LogReader
from analyzer.parser import LogParser
from database import Database
from exceptions import (
    AgentExecutionError,
    DuplicateIncidentError,
)
from logger import logger
from models import IncidentStatus, ParsedError
from orchestrator.context_builder import ContextBuilder
from orchestrator.launcher import Launcher


class Workflow:
    """
    Main AutoHeal workflow.
    """

    def __init__(self) -> None:
        self._database = Database()
        self._database.initialize()

        self._log_reader = LogReader()
        self._parser = LogParser()
        self._fingerprints = FingerprintGenerator()
        self._incidents = IncidentService(self._database)
        self._context_builder = ContextBuilder()
        self._launcher = Launcher()

    def run(self) -> None:
        """
        Execute one workflow cycle.
        """

        logger.info("Starting workflow cycle.")

        lines = self._log_reader.read_new_lines()

        if not lines:
            logger.info("No new log entries found.")
            return

        errors = self._parser.parse(lines)

        if not errors:
            logger.info("No runtime errors detected.")
            return

        for error in errors:
            self._process_error(error)

        logger.info("Workflow cycle completed.")

    def _process_error(self, error: ParsedError) -> None:
        """
        Process a single parsed runtime error.
        """

        fingerprint = self._fingerprints.generate(error)

        try:
            incident = self._incidents.create_incident(
                fingerprint=fingerprint,
                error_type=error.error_type,
                error_message=error.message,
                stack_trace=error.stack_trace,
                log_context=error.log_context,
            )

        except DuplicateIncidentError:
            logger.info(
                "Duplicate incident ignored (fingerprint=%s).",
                fingerprint,
            )
            return

        logger.info(
            "Created incident %s.",
            incident.incident_id,
        )

        context = self._context_builder.build(
            incident=incident,
            error=error,
        )

        import time

        max_attempts = 2

        for attempt in range(1, max_attempts + 1):

            logger.info(
                "[%s] Launching AI attempt %d.",
                incident.incident_id,
                attempt,
            )

            try:
                start_time = time.time()
                self._launcher.launch(context)
                elapsed = time.time() - start_time

                # Refresh incident status from the database to see if it was updated by MCP tools
                db_incident = self._incidents.get_incident(incident.incident_id)

                if db_incident and db_incident.status == IncidentStatus.PR_OPEN:
                    logger.info(
                        "[%s] Pull Request successfully created.",
                        incident.incident_id,
                    )
                    return

                # If the agent returned very quickly and the status is still NEW,
                # it means we launched the interactive IDE GUI which runs asynchronously.
                if elapsed < 5.0:
                    logger.info(
                        "[%s] Antigravity Agent GUI launched. "
                        "Waiting for the agent to resolve the incident in the IDE...",
                        incident.incident_id,
                    )
                    
                    # Poll the database for up to 5 minutes waiting for agent completion
                    for _ in range(60):
                        time.sleep(5)
                        db_incident = self._incidents.get_incident(incident.incident_id)
                        if db_incident and db_incident.status == IncidentStatus.PR_OPEN:
                            logger.info(
                                "[%s] Pull Request successfully created by GUI Agent.",
                                incident.incident_id,
                            )
                            return
                        if db_incident and db_incident.status == IncidentStatus.FAILED:
                            break
                    
                    raise AgentExecutionError("GUI Agent process timed out or failed to create a PR.")

                # Otherwise, it was a synchronous execution that failed to create a PR.
                raise AgentExecutionError("Agent process finished without creating a Pull Request.")

            except AgentExecutionError as exc:

                logger.warning(
                    "[%s] Attempt %d failed: %s",
                    incident.incident_id,
                    attempt,
                    exc,
                )

                incident = self._incidents.mark_attempt(
                    incident.incident_id,
                )

        self._incidents.update_incident(
            incident.incident_id,
            status=IncidentStatus.FAILED,
        )

        logger.error(
            "[%s] Maximum retry limit reached. Incident marked FAILED.",
            incident.incident_id,
        )

    def shutdown(self) -> None:
        """
        Release workflow resources.
        """

        self._database.close()

        logger.info("Workflow shutdown complete.")

    def __enter__(self) -> Workflow:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: Any,
    ) -> None:
        self.shutdown()