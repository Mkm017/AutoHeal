"""
Application logging configuration.

This module configures the application's logger and exposes a single
shared logger instance for the entire application.

Logs are written to:

- Console
- runtime/autoheal.log

The logger is configured exactly once.
"""

from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Any

from config import load_settings

_LOGGER_NAME = "autoheal"
_LOG_FILE_NAME = "autoheal.log"
_RUNTIME_DIRECTORY = Path("runtime")


def _build_formatter() -> logging.Formatter:
    """
    Create the application log formatter.
    """
    return logging.Formatter(
        fmt=(
            "%(asctime)s | "
            "%(levelname)-8s | "
            "%(name)s | "
            "%(module)s:%(lineno)d | "
            "%(message)s"
        ),
        datefmt="%Y-%m-%d %H:%M:%S",
    )


def _create_console_handler(
    formatter: logging.Formatter,
) -> logging.StreamHandler[Any]:
    """
    Create the console log handler.
    """
    handler = logging.StreamHandler()
    handler.setFormatter(formatter)
    return handler


def _create_file_handler(
    formatter: logging.Formatter,
) -> RotatingFileHandler:
    """
    Create the rotating file handler.
    """

    _RUNTIME_DIRECTORY.mkdir(
        parents=True,
        exist_ok=True,
    )

    handler = RotatingFileHandler(
        filename=_RUNTIME_DIRECTORY / _LOG_FILE_NAME,
        mode="a",
        maxBytes=5 * 1024 * 1024,
        backupCount=5,
        encoding="utf-8",
    )

    handler.setFormatter(formatter)

    return handler


def _configure_logger() -> logging.Logger:
    """
    Configure and return the shared application logger.
    """

    settings = load_settings()

    logger = logging.getLogger(_LOGGER_NAME)

    if logger.handlers:
        return logger

    level_name = settings.autoheal.log_level.upper()

    level = getattr(logging, level_name, logging.INFO)

    logger.setLevel(level)

    formatter = _build_formatter()

    logger.addHandler(
        _create_console_handler(formatter)
    )

    logger.addHandler(
        _create_file_handler(formatter)
    )

    logger.propagate = False

    return logger


logger = _configure_logger()