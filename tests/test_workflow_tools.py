from __future__ import annotations

from collections.abc import Generator
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from mcp.tools.workflow import (
    commit_and_push,
    create_fix_branch,
    create_pull_request,
    validate_fix,
)
from models import IncidentStatus


@pytest.fixture
def mock_workflow_env(
    tmp_path: Path,
) -> Generator[tuple[MagicMock, MagicMock]]:
    mock_settings = MagicMock()
    mock_settings.project.repository.path = tmp_path / "repo"
    mock_settings.project.repository.default_branch = "main"
    mock_settings.autoheal.github_token = "test-token"

    # Create directory so path exists check passes
    mock_settings.project.repository.path.mkdir(
        parents=True,
        exist_ok=True,
    )

    with patch(
        "mcp.tools.workflow.load_settings",
        return_value=mock_settings,
    ):
        with patch(
            "mcp.tools.workflow._service"
        ) as mock_svc_func:
            mock_service = MagicMock()
            mock_svc_func.return_value = mock_service
            yield mock_settings, mock_service


# ============================================================================
# create_fix_branch tests
# ============================================================================


def test_create_fix_branch_success(
    mock_workflow_env: tuple[MagicMock, MagicMock],
) -> None:
    _, mock_service = mock_workflow_env

    # Mock git checkout and branch creation succeeding
    with patch("subprocess.run") as mock_run:
        # 1. git checkout main
        # 2. git show-ref verify refs/heads/fix/INC-0001 (returns 1 for not found)
        # 3. git checkout -b fix/INC-0001
        mock_run.side_effect = [
            MagicMock(returncode=0, stderr=""),
            MagicMock(returncode=1),  # Branch does not exist
            MagicMock(returncode=0, stderr=""),
        ]

        result = create_fix_branch(incident_id="INC-0001")

        assert result["success"] is True
        assert result["branch_name"] == "fix/INC-0001"
        mock_service.update_incident.assert_called_once_with(
            incident_id="INC-0001",
            branch_name="fix/INC-0001",
        )


def test_create_fix_branch_checkout_fail(
    mock_workflow_env: tuple[MagicMock, MagicMock],
) -> None:
    with patch("subprocess.run") as mock_run:
        # git checkout default_branch fails
        mock_run.return_value = MagicMock(
            returncode=1,
            stderr="error: pathspec 'main' did not match any file(s)",
        )

        result = create_fix_branch(incident_id="INC-0001")

        assert result["success"] is False
        assert "Failed to checkout default branch" in result["message"]


# ============================================================================
# validate_fix tests
# ============================================================================


def test_validate_fix_success(
    mock_workflow_env: tuple[MagicMock, MagicMock],
) -> None:
    with patch("subprocess.run") as mock_run:
        mock_run.return_value = MagicMock(
            returncode=0,
            stdout="OK",
            stderr="",
        )

        result = validate_fix(
            incident_id="INC-0001",
            command="pytest",
        )

        assert result["success"] is True
        assert result["stdout"] == "OK"


def test_validate_fix_failure(
    mock_workflow_env: tuple[MagicMock, MagicMock],
) -> None:
    with patch("subprocess.run") as mock_run:
        mock_run.return_value = MagicMock(
            returncode=1,
            stdout="",
            stderr="Tests failed",
        )

        result = validate_fix(
            incident_id="INC-0001",
            command="pytest",
        )

        assert result["success"] is False
        assert "Validation failed" in result["message"]
        assert result["stderr"] == "Tests failed"


# ============================================================================
# commit_and_push tests
# ============================================================================


def test_commit_and_push_success(
    mock_workflow_env: tuple[MagicMock, MagicMock],
) -> None:
    with patch("subprocess.run") as mock_run:
        # Mocking subcommands:
        # 1. git branch --show-current -> fix/INC-0001
        # 2. git add -A -> success
        # 3. git status --porcelain -> M file.py (has changes)
        # 4. git commit -m msg -> success
        # 5. git remote -> origin
        # 6. git push -> success
        mock_run.side_effect = [
            MagicMock(returncode=0, stdout="fix/INC-0001\n"),
            MagicMock(returncode=0),
            MagicMock(returncode=0, stdout="M file.py\n"),
            MagicMock(returncode=0),
            MagicMock(returncode=0, stdout="origin\n"),
            MagicMock(returncode=0),
        ]

        result = commit_and_push(
            incident_id="INC-0001",
            commit_message="fix bug",
        )

        assert result["success"] is True
        assert "committed and pushed" in result["message"]


def test_commit_and_push_no_origin(
    mock_workflow_env: tuple[MagicMock, MagicMock],
) -> None:
    with patch("subprocess.run") as mock_run:
        # 1. git branch --show-current -> fix/INC-0001
        # 2. git add -A -> success
        # 3. git status --porcelain -> M file.py
        # 4. git commit -m msg -> success
        # 5. git remote -> empty (no origin)
        mock_run.side_effect = [
            MagicMock(returncode=0, stdout="fix/INC-0001\n"),
            MagicMock(returncode=0),
            MagicMock(returncode=0, stdout="M file.py\n"),
            MagicMock(returncode=0),
            MagicMock(returncode=0, stdout="\n"),
        ]

        result = commit_and_push(
            incident_id="INC-0001",
            commit_message="fix bug",
        )

        assert result["success"] is False
        assert "No remote 'origin' configured" in result["message"]


# ============================================================================
# create_pull_request tests
# ============================================================================


def test_create_pull_request_success(
    mock_workflow_env: tuple[MagicMock, MagicMock],
) -> None:
    _, mock_service = mock_workflow_env

    # 1. git branch --show-current -> fix/INC-0001
    # 2. git remote get-url origin -> git@github.com:owner/repo.git
    with patch("subprocess.run") as mock_run:
        mock_run.side_effect = [
            MagicMock(returncode=0, stdout="fix/INC-0001\n"),
            MagicMock(
                returncode=0,
                stdout="git@github.com:owner/repo.git\n",
            ),
        ]

        # Mock urllib response
        mock_response = MagicMock()
        mock_response.read.return_value = (
            b'{"html_url": "https://github.com/owner/repo/pull/1"}'
        )

        with patch("urllib.request.urlopen") as mock_urlopen:
            mock_urlopen.return_value.__enter__.return_value = (
                mock_response
            )

            result = create_pull_request(
                incident_id="INC-0001",
                title="Fix bug",
                body="Details",
            )

            assert result["success"] is True
            assert (
                result["pr_url"]
                == "https://github.com/owner/repo/pull/1"
            )
            mock_service.update_incident.assert_called_once_with(
                incident_id="INC-0001",
                status=IncidentStatus.PR_OPEN,
                pr_url="https://github.com/owner/repo/pull/1",
            )


def test_create_pull_request_no_token(
    mock_workflow_env: tuple[MagicMock, MagicMock],
) -> None:
    mock_settings, _ = mock_workflow_env
    mock_settings.autoheal.github_token = ""  # No token

    with patch("subprocess.run") as mock_run:
        mock_run.side_effect = [
            MagicMock(returncode=0, stdout="fix/INC-0001\n"),
            MagicMock(
                returncode=0,
                stdout="git@github.com:owner/repo.git\n",
            ),
        ]

        result = create_pull_request(
            incident_id="INC-0001",
            title="Fix bug",
            body="Details",
        )

        assert result["success"] is False
        assert "GITHUB_TOKEN is not configured" in result["message"]
