"""
Context builder.

Responsible for assembling the context package passed to the Antigravity Agent.
"""

from __future__ import annotations

from config import load_settings
from models import ContextPackage, Incident, ParsedError


class ContextBuilder:
    """
    Builds the context package payload for the Antigravity Agent.
    """

    def __init__(self) -> None:
        self._settings = load_settings()

    def build(
        self,
        incident: Incident,
        error: ParsedError,
    ) -> ContextPackage:
        """
        Build the context package for the agent.

        Parameters
        ----------
        incident:
            The created incident metadata.
        error:
            The parsed runtime error detail.

        Returns
        -------
        ContextPackage
            Fully populated context package.
        """

        repo_path = (
            self._settings.project.repository.path.resolve()
        )

        return ContextPackage(
            incident=incident,
            error=error,
            repository_path=str(repo_path),
            default_branch=self._settings.project.repository.default_branch,
        )
