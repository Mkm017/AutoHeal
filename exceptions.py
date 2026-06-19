"""
Custom exception hierarchy for AutoHeal AI.

All project-specific exceptions inherit from AutoHealError.
"""

from __future__ import annotations


class AutoHealError(Exception):
    """Base exception for all AutoHeal AI exceptions."""


# ============================================================================
# Configuration
# ============================================================================


class ConfigurationError(AutoHealError):
    """Raised when AutoHeal configuration is invalid."""


class ProjectConfigurationError(ConfigurationError):
    """Raised when the project configuration is invalid."""


# ============================================================================
# Database
# ============================================================================


class DatabaseError(AutoHealError):
    """Raised when a database operation fails."""


# ============================================================================
# Incident Management
# ============================================================================


class IncidentError(AutoHealError):
    """Base exception for incident operations."""


class DuplicateIncidentError(IncidentError):
    """Raised when attempting to create a duplicate incident."""


class IncidentNotFoundError(IncidentError):
    """Raised when an incident cannot be found."""


class InvalidIncidentStatusError(IncidentError):
    """Raised when an invalid incident status is supplied."""


# ============================================================================
# Log Reader / Parser
# ============================================================================


class LogReaderError(AutoHealError):
    """Raised when application logs cannot be read."""


class ParserError(AutoHealError):
    """Raised when log parsing fails."""


class FingerprintError(AutoHealError):
    """Raised when fingerprint generation fails."""


# ============================================================================
# Workflow
# ============================================================================


class WorkflowError(AutoHealError):
    """Raised when workflow execution fails."""


class RetryLimitExceededError(WorkflowError):
    """Raised when the maximum retry limit has been reached."""


# ============================================================================
# Launcher
# ============================================================================


class AgentLaunchError(AutoHealError):
    """Raised when the Antigravity Agent cannot be launched."""


class AgentExecutionError(AutoHealError):
    """Raised when the Antigravity Agent execution fails."""


# ============================================================================
# Git / Pull Request
# ============================================================================


class GitOperationError(AutoHealError):
    """Raised when a Git operation fails."""


class PullRequestError(AutoHealError):
    """Raised when Pull Request creation fails."""


# ============================================================================
# Validation
# ============================================================================


class ValidationError(AutoHealError):
    """Raised when build or test validation fails."""


# ============================================================================
# MCP
# ============================================================================


class MCPError(AutoHealError):
    """Base exception for MCP-related errors."""


class MCPToolError(MCPError):
    """Raised when an MCP tool execution fails."""