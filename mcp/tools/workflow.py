"""
Workflow operations MCP tools.
"""

from __future__ import annotations

import json
import re
import subprocess
import urllib.error
import urllib.request
from typing import Any

from mcp.server.fastmcp import FastMCP

from analyzer.incidents import IncidentService
from config import load_settings
from logger import logger
from mcp.server import mcp as _mcp
from models import IncidentStatus

mcp: FastMCP = _mcp  # type: ignore[assignment]


def _service() -> IncidentService:
    from database import Database

    database = Database()
    database.initialize()
    return IncidentService(database)


@mcp.tool()
def create_fix_branch(
    incident_id: str,
) -> dict[str, Any]:
    """
    Create a new git branch in the target repository for fixing the incident.

    Args:
        incident_id: Incident identifier.

    Returns:
        Status and branch name.
    """
    try:
        settings = load_settings()
        repo_path = settings.project.repository.path.resolve()
        default_branch = settings.project.repository.default_branch

        if not repo_path.exists():
            return {
                "success": False,
                "message": f"Repository path does not exist: {repo_path}",
            }

        # Step 1: Ensure we checkout the default branch first
        checkout_res = subprocess.run(
            ["git", "checkout", default_branch],
            cwd=str(repo_path),
            capture_output=True,
            text=True,
        )
        if checkout_res.returncode != 0:
            err_msg = checkout_res.stderr.strip()
            return {
                "success": False,
                "message": f"Failed to checkout default branch '{default_branch}': {err_msg}",
            }

        # Step 2: Create and checkout a new branch fix/{incident_id}
        branch_name = f"fix/{incident_id}"

        # Check if branch already exists
        branch_check = subprocess.run(
            ["git", "show-ref", "--verify", f"refs/heads/{branch_name}"],
            cwd=str(repo_path),
            capture_output=True,
        )

        if branch_check.returncode == 0:
            # Branch exists, just check it out
            create_res = subprocess.run(
                ["git", "checkout", branch_name],
                cwd=str(repo_path),
                capture_output=True,
                text=True,
            )
        else:
            # Create and checkout
            create_res = subprocess.run(
                ["git", "checkout", "-b", branch_name],
                cwd=str(repo_path),
                capture_output=True,
                text=True,
            )

        if create_res.returncode != 0:
            err_msg = create_res.stderr.strip()
            return {
                "success": False,
                "message": f"Failed to create/checkout branch '{branch_name}': {err_msg}",
            }

        # Step 3: Update database
        service = _service()
        service.update_incident(
            incident_id=incident_id,
            branch_name=branch_name,
        )

        return {
            "success": True,
            "message": f"Branch '{branch_name}' checked out successfully.",
            "branch_name": branch_name,
        }

    except Exception as exc:
        return {
            "success": False,
            "message": f"Unexpected error creating branch: {exc}",
        }


@mcp.tool()
def validate_fix(
    incident_id: str,
    command: str | None = None,
) -> dict[str, Any]:
    """
    Validate the code fix by running validation commands in the target repository.

    Args:
        incident_id: Incident identifier.
        command: Optional specific validation command to run (e.g. 'pytest', 'npm test').
                 If not provided, the tool will attempt to auto-detect and run standard tests.

    Returns:
        Validation execution results.
    """
    try:
        settings = load_settings()
        repo_path = settings.project.repository.path.resolve()

        if not repo_path.exists():
            return {
                "success": False,
                "message": f"Repository path does not exist: {repo_path}",
            }

        if not command:
            # Auto-detect validation command
            if (repo_path / "pyproject.toml").exists() or (
                repo_path / "requirements.txt"
            ).exists():
                command = "pytest"
            elif (repo_path / "package.json").exists():
                command = "npm test"
            elif (repo_path / "pom.xml").exists():
                command = "mvn test"
            elif (repo_path / "build.gradle").exists():
                command = "gradlew test"
            else:
                return {
                    "success": False,
                    "message": "No validation command provided and none could be auto-detected.",
                }

        result = subprocess.run(
            command,
            shell=True,
            cwd=str(repo_path),
            capture_output=True,
            text=True,
        )

        if result.returncode == 0:
            return {
                "success": True,
                "message": "Validation succeeded.",
                "stdout": result.stdout,
                "stderr": result.stderr,
            }
        else:
            return {
                "success": False,
                "message": f"Validation failed with exit code {result.returncode}.",
                "stdout": result.stdout,
                "stderr": result.stderr,
            }

    except Exception as exc:
        return {
            "success": False,
            "message": f"Unexpected error during validation: {exc}",
        }


@mcp.tool()
def commit_and_push(
    incident_id: str,
    commit_message: str,
) -> dict[str, Any]:
    """
    Stage all changes, commit them, and push the branch to the remote origin repository.

    Args:
        incident_id: Incident identifier.
        commit_message: Message to commit with.

    Returns:
        Result of the commit and push operations.
    """
    try:
        settings = load_settings()
        repo_path = settings.project.repository.path.resolve()

        if not repo_path.exists():
            return {
                "success": False,
                "message": f"Repository path does not exist: {repo_path}",
            }

        # Step 1: Get current branch
        branch_result = subprocess.run(
            ["git", "branch", "--show-current"],
            cwd=str(repo_path),
            capture_output=True,
            text=True,
        )
        if branch_result.returncode != 0:
            return {
                "success": False,
                "message": f"Failed to get current branch: {branch_result.stderr.strip()}",
            }

        branch_name = branch_result.stdout.strip()
        if not branch_name:
            return {
                "success": False,
                "message": "Not currently on any branch.",
            }

        # Step 2: Add all changes
        add_result = subprocess.run(
            ["git", "add", "-A"],
            cwd=str(repo_path),
            capture_output=True,
            text=True,
        )
        if add_result.returncode != 0:
            return {
                "success": False,
                "message": f"Failed to stage changes: {add_result.stderr.strip()}",
            }

        # Step 3: Check if there's anything to commit
        status_result = subprocess.run(
            ["git", "status", "--porcelain"],
            cwd=str(repo_path),
            capture_output=True,
            text=True,
        )
        if status_result.returncode != 0:
            return {
                "success": False,
                "message": f"Failed to check git status: {status_result.stderr.strip()}",
            }

        if not status_result.stdout.strip():
            logger.info("No new changes staged to commit.")
        else:
            # Commit changes
            commit_result = subprocess.run(
                ["git", "commit", "-m", commit_message],
                cwd=str(repo_path),
                capture_output=True,
                text=True,
            )
            if commit_result.returncode != 0:
                return {
                    "success": False,
                    "message": f"Failed to commit changes: {commit_result.stderr.strip()}",
                }

        # Step 4: Push to origin
        remote_check = subprocess.run(
            ["git", "remote"],
            cwd=str(repo_path),
            capture_output=True,
            text=True,
        )
        if remote_check.returncode != 0:
            return {
                "success": False,
                "message": f"Failed to list git remotes: {remote_check.stderr.strip()}",
            }

        remotes = remote_check.stdout.strip().split()
        if "origin" not in remotes:
            return {
                "success": False,
                "message": "No remote 'origin' configured in the repository. Cannot push.",
            }

        push_result = subprocess.run(
            ["git", "push", "-u", "origin", branch_name],
            cwd=str(repo_path),
            capture_output=True,
            text=True,
        )
        if push_result.returncode != 0:
            return {
                "success": False,
                "message": f"Git push to origin failed: {push_result.stderr.strip()}",
            }

        return {
            "success": True,
            "message": f"Changes committed and pushed to branch '{branch_name}' on origin.",
            "branch_name": branch_name,
        }

    except Exception as exc:
        return {
            "success": False,
            "message": f"Unexpected error during commit/push: {exc}",
        }


@mcp.tool()
def create_pull_request(
    incident_id: str,
    title: str,
    body: str,
) -> dict[str, Any]:
    """
    Create a GitHub Pull Request for the incident fix branch.

    Args:
        incident_id: Incident identifier.
        title: PR title.
        body: PR description.

    Returns:
        Pull Request URL or error.
    """
    try:
        settings = load_settings()
        repo_path = settings.project.repository.path.resolve()
        github_token = settings.autoheal.github_token
        default_branch = settings.project.repository.default_branch

        if not repo_path.exists():
            return {
                "success": False,
                "message": f"Repository path does not exist: {repo_path}",
            }

        # Step 1: Get current branch name
        branch_result = subprocess.run(
            ["git", "branch", "--show-current"],
            cwd=str(repo_path),
            capture_output=True,
            text=True,
        )
        if (
            branch_result.returncode != 0
            or not branch_result.stdout.strip()
        ):
            return {
                "success": False,
                "message": "Could not determine current git branch name.",
            }
        branch_name = branch_result.stdout.strip()

        # Step 2: Get remote origin URL to parse owner and repo
        remote_url_result = subprocess.run(
            ["git", "remote", "get-url", "origin"],
            cwd=str(repo_path),
            capture_output=True,
            text=True,
        )
        if remote_url_result.returncode != 0:
            return {
                "success": False,
                "message": "No remote 'origin' URL found in the repository.",
            }
        remote_url = remote_url_result.stdout.strip()

        match = re.search(
            r"github\.com[:/](?P<owner>[^/]+)/(?P<repo>[^/.]+)(?:\.git)?",
            remote_url,
        )
        if not match:
            return {
                "success": False,
                "message": f"Remote origin URL '{remote_url}' is not a recognized GitHub URL.",
            }

        owner = match.group("owner")
        repo = match.group("repo")

        if not github_token:
            return {
                "success": False,
                "message": "GITHUB_TOKEN is not configured in the environment settings.",
            }

        # Step 3: Make GitHub API request
        url = (
            f"https://api.github.com/repos/{owner}/{repo}/pulls"
        )
        headers = {
            "Authorization": f"Bearer {github_token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "Content-Type": "application/json",
            "User-Agent": "AutoHeal-AI",
        }
        payload = {
            "title": title,
            "body": body,
            "head": branch_name,
            "base": default_branch,
        }

        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers=headers,
            method="POST",
        )

        try:
            with urllib.request.urlopen(req) as response:
                res_data = json.loads(
                    response.read().decode("utf-8")
                )
                pr_url = res_data.get("html_url")

                # Update database
                service = _service()
                service.update_incident(
                    incident_id=incident_id,
                    status=IncidentStatus.PR_OPEN,
                    pr_url=pr_url,
                )

                return {
                    "success": True,
                    "message": "Pull Request created successfully on GitHub.",
                    "pr_url": pr_url,
                }
        except urllib.error.HTTPError as exc:
            err_body = exc.read().decode("utf-8")
            try:
                err_json = json.loads(err_body)
                err_msg = err_json.get(
                    "message",
                    err_body,
                )
            except Exception:
                err_msg = err_body
            return {
                "success": False,
                "message": f"GitHub API error ({exc.code}): {err_msg}",
            }

    except Exception as exc:
        return {
            "success": False,
            "message": f"Failed to create Pull Request: {exc}",
        }
