"""
Log reader.

Responsible for reading only newly appended log entries, tracking byte offsets,
and handling log rotation.
"""

from __future__ import annotations

import json
from pathlib import Path

from config import load_settings
from exceptions import LogReaderError
from logger import logger


class LogReader:
    """
    Reads newly appended log entries and tracks file offsets.
    """

    def __init__(
        self,
        offset_file: Path | None = None,
    ) -> None:
        try:
            settings = load_settings()
            self._log_file = settings.project.logs.file.resolve()

            if offset_file is not None:
                self._offset_file = offset_file.resolve()
            else:
                self._offset_file = Path("runtime/offsets.json").resolve()

        except Exception as exc:
            raise LogReaderError(
                f"Failed to initialize LogReader: {exc}"
            ) from exc

    def read_new_lines(self) -> list[str]:
        """
        Read only newly appended log entries.

        Tracks byte offsets and handles log rotation.

        Returns
        -------
        list[str]
            List of newly read log lines.
        """

        if not self._log_file.exists():
            logger.warning(
                "Log file %s does not exist.",
                self._log_file,
            )
            return []

        try:
            # 1. Load last offset
            offset = 0
            if self._offset_file.exists():
                try:
                    with self._offset_file.open(
                        "r",
                        encoding="utf-8",
                    ) as f:
                        data = json.load(f)
                        offset = data.get(
                            str(self._log_file),
                            0,
                        )

                except (json.JSONDecodeError, OSError) as exc:
                    logger.warning(
                        "Failed to read offset file %s: %s. Starting from 0.",
                        self._offset_file,
                        exc,
                    )
                    offset = 0

            # 2. Check current file size to handle rotation
            stat = self._log_file.stat()
            file_size = stat.st_size

            if file_size < offset:
                logger.info(
                    "Log rotation detected for %s (size %d < offset %d). Resetting offset.",
                    self._log_file,
                    file_size,
                    offset,
                )
                offset = 0

            # 3. Read new content
            new_lines: list[str] = []
            new_offset = offset

            if file_size > offset:
                with self._log_file.open("rb") as f:
                    f.seek(offset)
                    content_bytes = f.read(
                        file_size - offset
                    )

                if content_bytes:
                    # Look for the last newline character to avoid partial line reads
                    last_newline_idx = content_bytes.rfind(
                        b"\n"
                    )

                    if last_newline_idx != -1:
                        # We only process up to the last complete line
                        complete_bytes = content_bytes[
                            : last_newline_idx + 1
                        ]
                        new_offset = offset + len(
                            complete_bytes
                        )

                        content_str = complete_bytes.decode(
                            "utf-8",
                            errors="replace",
                        )

                        # Split lines but keep empty lines if they are complete
                        raw_lines = content_str.split(
                            "\n"
                        )

                        if (
                            raw_lines
                            and raw_lines[-1] == ""
                        ):
                            raw_lines.pop()

                        new_lines = [
                            line.replace("\r", "") + "\n"
                            for line in raw_lines
                        ]
                    else:
                        # No complete lines yet in the new chunk
                        logger.debug(
                            "No newline found in new log chunk; skipping read."
                        )
                        return []

            # 4. Save new offset
            self._offset_file.parent.mkdir(
                parents=True,
                exist_ok=True,
            )

            all_offsets = {}

            if self._offset_file.exists():
                try:
                    with self._offset_file.open(
                        "r",
                        encoding="utf-8",
                    ) as f:
                        all_offsets = json.load(f)

                except Exception:
                    pass

            all_offsets[
                str(self._log_file)
            ] = new_offset

            with self._offset_file.open(
                "w",
                encoding="utf-8",
            ) as f:
                json.dump(
                    all_offsets,
                    f,
                    indent=2,
                )

            return new_lines

        except OSError as exc:
            raise LogReaderError(
                f"Error reading log file: {exc}"
            ) from exc
