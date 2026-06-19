"""
Application log parser.

The parser converts newly read log lines into structured ParsedError
objects.

Responsibilities:
- Detect runtime errors.
- Extract complete stack traces.
- Capture surrounding log context.
- Produce ParsedError objects.

The parser does not:
- Generate fingerprints.
- Create incidents.
- Perform duplicate detection.
"""

from __future__ import annotations

import re
from collections import deque

from exceptions import ParserError
from models import ParsedError


class LogParser:
    """
    Parses application logs into structured runtime errors.
    """

    _ERROR_PATTERN = re.compile(
        r"\b(ERROR|FATAL|CRITICAL|EXCEPTION)\b",
        re.IGNORECASE,
    )

    _STACK_TRACE_PATTERN = re.compile(
        r"^(?!\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2})"
    )

    _SOURCE_PATTERN = re.compile(
        r"File \"(?P<file>[^\"]+)\", line (?P<line>\d+)"
    )

    _CONTEXT_LINES = 5

    def parse(
        self,
        lines: list[str],
    ) -> list[ParsedError]:
        """
        Parse log lines into ParsedError objects.
        """

        if not lines:
            return []

        errors: list[ParsedError] = []

        previous_context: deque[str] = deque(
            maxlen=self._CONTEXT_LINES
        )

        index = 0

        while index < len(lines):

            line = lines[index].rstrip("\n")

            if not self._is_error_line(line):
                previous_context.append(line)
                index += 1
                continue

            try:
                parsed_error, consumed = self._parse_error(
                    lines=lines,
                    start_index=index,
                    previous_context=list(previous_context),
                )

                errors.append(parsed_error)

                index += consumed

            except Exception as exc:
                raise ParserError(
                    f"Failed to parse log entry at line {index + 1}: {exc}"
                ) from exc

        return errors

    def _parse_error(
        self,
        lines: list[str],
        start_index: int,
        previous_context: list[str],
    ) -> tuple[ParsedError, int]:
        """
        Parse a single runtime error.
        """

        error_line = lines[start_index].rstrip("\n")

        stack_trace = [error_line]

        consumed = 1

        current = start_index + 1

        while current < len(lines):

            candidate = lines[current].rstrip("\n")

            if self._STACK_TRACE_PATTERN.match(candidate):
                stack_trace.append(candidate)
                consumed += 1
                current += 1
                continue

            break

        source_file = None
        source_line = None

        for line in stack_trace:

            match = self._SOURCE_PATTERN.search(line)

            if match:
                source_file = match.group("file")

                source_line = int(match.group("line"))

        return (
            ParsedError(
                timestamp=None,
                error_type=self._extract_error_type(
                    error_line
                ),
                message=error_line,
                stack_trace=stack_trace,
                log_context=previous_context,
                source_file=source_file,
                source_line=source_line,
                raw_error="\n".join(stack_trace),
            ),
            consumed,
        )

    @classmethod
    def _is_error_line(
        cls,
        line: str,
    ) -> bool:
        """
        Determine whether the line begins an error.
        """

        return bool(
            cls._ERROR_PATTERN.search(line)
        )

    @staticmethod
    def _extract_error_type(
        message: str,
    ) -> str:
        """
        Extract the exception or error type.
        """

        tokens = re.findall(
            r"[A-Za-z_][A-Za-z0-9_]*(?:Exception|Error)",
            message,
        )

        if tokens:
            return str(tokens[-1])

        return "UnknownError"