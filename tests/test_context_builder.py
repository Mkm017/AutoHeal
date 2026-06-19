from collections.abc import Generator
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from models import Incident, IncidentStatus, ParsedError
from orchestrator.context_builder import ContextBuilder


@pytest.fixture
def mock_context_env(tmp_path: Path) -> Generator[MagicMock]:
    mock_settings = MagicMock()
    mock_settings.project.repository.path = tmp_path / "repo"
    mock_settings.project.repository.default_branch = "main"

    with patch(
        "orchestrator.context_builder.load_settings",
        return_value=mock_settings,
    ):
        yield mock_settings


def test_context_builder_build(
    mock_context_env: MagicMock, tmp_path: Path
) -> None:
    builder = ContextBuilder()

    now = datetime.now(UTC)

    incident = Incident(
        incident_id="INC-0001",
        fingerprint="fingerprint123",
        error_type="ValueError",
        status=IncidentStatus.NEW,
        attempts=0,
        created_at=now,
        updated_at=now,
    )

    error = ParsedError(
        error_type="ValueError",
        message="Invalid value",
        stack_trace=["ValueError: Invalid value", "  at main.py:10"],
        log_context=["line 1", "line 2"],
        source_file="main.py",
        source_line=10,
        raw_error="ValueError: Invalid value\n  at main.py:10",
    )

    context = builder.build(incident=incident, error=error)

    assert context.incident == incident
    assert context.error == error
    assert context.repository_path == str(
        (tmp_path / "repo").resolve()
    )
    assert context.default_branch == "main"
