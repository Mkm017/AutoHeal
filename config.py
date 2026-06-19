"""
Application configuration loader.

Loads and validates:

1. AutoHeal AI configuration (.env)
2. Target project configuration (project.yaml)

This module is the single source of truth for application configuration.
No other module should directly access .env or project.yaml.
"""

from __future__ import annotations

from pathlib import Path

import yaml  # type: ignore[import-untyped]
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from pydantic_settings import BaseSettings, SettingsConfigDict

from exceptions import ConfigurationError, ProjectConfigurationError


class AutoHealSettings(BaseSettings):
    """Configuration loaded from the .env file."""

    database_path: Path = Field(alias="DATABASE_PATH")

    log_level: str = Field(alias="LOG_LEVEL")

    check_interval_seconds: int = Field(
        alias="CHECK_INTERVAL_SECONDS",
        gt=0,
    )

    max_retries: int = Field(
        alias="MAX_RETRIES",
        ge=1,
    )

    antigravity_executable: Path = Field(
        alias="ANTIGRAVITY_EXECUTABLE"
    )

    github_token: str = Field(alias="GITHUB_TOKEN")

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        frozen=True,
        extra="ignore",
    )


class ProjectMetadata(BaseModel):
    """Project metadata."""

    name: str

    model_config = ConfigDict(frozen=True)


class RepositoryConfig(BaseModel):
    """Repository configuration."""

    path: Path

    default_branch: str

    model_config = ConfigDict(frozen=True)


class LogConfig(BaseModel):
    """Application log configuration."""

    file: Path

    model_config = ConfigDict(frozen=True)


class ProjectSettings(BaseModel):
    """Configuration describing the target project."""

    project: ProjectMetadata

    repository: RepositoryConfig

    logs: LogConfig

    model_config = ConfigDict(frozen=True)


class Settings(BaseModel):
    """Combined application settings."""

    autoheal: AutoHealSettings

    project: ProjectSettings

    model_config = ConfigDict(frozen=True)


def _load_project_configuration(
    project_file: Path,
) -> ProjectSettings:
    """
    Load and validate project.yaml.

    Parameters
    ----------
    project_file:
        Path to the project configuration file.

    Returns
    -------
    ProjectSettings
        Validated project configuration.

    Raises
    ------
    ProjectConfigurationError
        If the configuration cannot be loaded or validated.
    """

    if not project_file.exists():
        raise ProjectConfigurationError(
            f"Project configuration file not found: {project_file}"
        )

    try:
        with project_file.open(
            "r",
            encoding="utf-8",
        ) as file:
            data = yaml.safe_load(file)

    except OSError as exc:
        raise ProjectConfigurationError(
            f"Unable to read project configuration: {exc}"
        ) from exc

    if data is None:
        raise ProjectConfigurationError(
            "Project configuration file is empty."
        )

    try:
        project = ProjectSettings.model_validate(data)

    except ValidationError as exc:
        raise ProjectConfigurationError(
            "Invalid project configuration."
        ) from exc

    return ProjectSettings(
        project=project.project,
        repository=RepositoryConfig(
            path=project.repository.path.expanduser().resolve(),
            default_branch=project.repository.default_branch,
        ),
        logs=LogConfig(
            file=project.logs.file.expanduser().resolve(),
        ),
    )


def load_settings(
    project_file: str | Path = "project.yaml",
) -> Settings:
    """
    Load and validate application configuration.

    Parameters
    ----------
    project_file:
        Path to the target project configuration.

    Returns
    -------
    Settings
        Immutable application configuration.

    Raises
    ------
    ConfigurationError
        If .env configuration is invalid.

    ProjectConfigurationError
        If project.yaml is invalid.
    """

    try:
        autoheal = AutoHealSettings()  # type: ignore[call-arg]

    except ValidationError as exc:
        raise ConfigurationError(
            "Invalid AutoHeal configuration."
        ) from exc

    project = _load_project_configuration(
        Path(project_file),
    )

    return Settings(
        autoheal=autoheal,
        project=project,
    )