from collections.abc import Generator
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from analyzer.log_reader import LogReader
from exceptions import LogReaderError


@pytest.fixture
def mock_log_env(tmp_path: Path) -> Generator[tuple[Path, Path]]:
    log_file = tmp_path / "test_app.log"
    offset_file = tmp_path / "test_offsets.json"

    # Create mock settings
    mock_settings = MagicMock()
    mock_settings.project.logs.file = log_file
    mock_settings.autoheal.database_path = tmp_path / "autoheal.db"

    with patch(
        "analyzer.log_reader.load_settings",
        return_value=mock_settings,
    ):
        yield log_file, offset_file


def test_read_new_lines_empty_file(mock_log_env: tuple[Path, Path]) -> None:
    log_file, offset_file = mock_log_env

    # File does not exist yet
    reader = LogReader(offset_file=offset_file)
    assert reader.read_new_lines() == []

    # File exists but is empty
    log_file.touch()
    assert reader.read_new_lines() == []


def test_read_new_lines_basic(mock_log_env: tuple[Path, Path]) -> None:
    log_file, offset_file = mock_log_env

    # Write initial lines
    log_file.write_text("line1\nline2\n", encoding="utf-8")

    reader = LogReader(offset_file=offset_file)
    lines = reader.read_new_lines()

    assert lines == ["line1\n", "line2\n"]

    # Read again, should return empty list
    assert reader.read_new_lines() == []

    # Write more lines
    with log_file.open("a", encoding="utf-8") as f:
        f.write("line3\n")

    assert reader.read_new_lines() == ["line3\n"]


def test_read_new_lines_partial_line(mock_log_env: tuple[Path, Path]) -> None:
    log_file, offset_file = mock_log_env

    # Write partial content (no trailing newline)
    log_file.write_text("line1\nincomplete_line", encoding="utf-8")

    reader = LogReader(offset_file=offset_file)
    lines = reader.read_new_lines()

    # Should only read up to the last newline
    assert lines == ["line1\n"]

    # Now append newline to complete the line
    with log_file.open("a", encoding="utf-8") as f:
        f.write("\n")

    assert reader.read_new_lines() == ["incomplete_line\n"]


def test_log_rotation(mock_log_env: tuple[Path, Path]) -> None:
    log_file, offset_file = mock_log_env

    # Write initial content
    log_file.write_text("line1\nline2\n", encoding="utf-8")

    reader = LogReader(offset_file=offset_file)
    assert reader.read_new_lines() == ["line1\n", "line2\n"]

    # Rotate log (truncate file to 0 size, or rewrite it with smaller content)
    log_file.write_text("rot\n", encoding="utf-8")

    # Should detect rotation and read from beginning
    assert reader.read_new_lines() == ["rot\n"]


def test_log_reader_initialization_failure() -> None:
    with patch(
        "analyzer.log_reader.load_settings",
        side_effect=Exception("Load error"),
    ):
        with pytest.raises(LogReaderError):
            LogReader()


def test_read_new_lines_io_error(mock_log_env: tuple[Path, Path]) -> None:
    log_file, offset_file = mock_log_env
    log_file.write_text("line1\n", encoding="utf-8")

    reader = LogReader(offset_file=offset_file)

    # Patch open to fail
    with patch.object(Path, "open", side_effect=OSError("Read error")):
        with pytest.raises(LogReaderError):
            reader.read_new_lines()
