"""
SQLite database management.

This module is responsible only for:

- Opening the SQLite connection
- Initializing the database schema
- Executing SQL statements
- Managing transactions
- Closing the database connection

Business logic belongs in analyzer/incidents.py.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any

from config import load_settings
from exceptions import DatabaseError
from logger import logger


class Database:
    """
    SQLite database wrapper.
    """

    def __init__(self) -> None:
        settings = load_settings()

        self._database_path = settings.autoheal.database_path.resolve()

        self._database_path.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        try:
            self._connection = sqlite3.connect(
                database=self._database_path,
                detect_types=sqlite3.PARSE_DECLTYPES,
            )

        except sqlite3.Error as exc:
            raise DatabaseError(
                f"Unable to connect to database: {exc}"
            ) from exc

        self._connection.row_factory = sqlite3.Row

        self._connection.execute(
            "PRAGMA foreign_keys = ON;"
        )

        self._connection.execute(
            "PRAGMA journal_mode = WAL;"
        )

    @property
    def connection(self) -> sqlite3.Connection:
        """
        Return the active SQLite connection.
        """

        return self._connection

    def initialize(self) -> None:
        """
        Initialize the database schema.
        """

        schema_path = Path("database/schema.sql")

        if not schema_path.exists():
            raise DatabaseError(
                f"Schema file not found: {schema_path}"
            )

        try:
            schema = schema_path.read_text(
                encoding="utf-8",
            )

            self._connection.executescript(schema)
            self._connection.commit()

            # Dynamic schema migration for older databases
            cursor = self._connection.execute("PRAGMA table_info(incidents);")
            columns = [row["name"] for row in cursor.fetchall()]

            if columns:
                migrated = False
                if "error_message" not in columns:
                    self._connection.execute("ALTER TABLE incidents ADD COLUMN error_message TEXT;")
                    migrated = True
                if "stack_trace" not in columns:
                    self._connection.execute("ALTER TABLE incidents ADD COLUMN stack_trace TEXT;")
                    migrated = True
                if "log_context" not in columns:
                    self._connection.execute("ALTER TABLE incidents ADD COLUMN log_context TEXT;")
                    migrated = True
                if migrated:
                    self._connection.commit()
                    logger.info("Database schema migrated successfully.")

            logger.info(
                "Database initialized successfully."
            )

        except (sqlite3.Error, OSError) as exc:
            raise DatabaseError(
                f"Failed to initialize database: {exc}"
            ) from exc

    def execute(
        self,
        query: str,
        parameters: tuple[Any, ...] = (),
    ) -> sqlite3.Cursor:
        """
        Execute an INSERT, UPDATE or DELETE statement.
        """

        try:
            cursor = self._connection.execute(
                query,
                parameters,
            )

            self._connection.commit()

            return cursor

        except sqlite3.Error as exc:
            self._connection.rollback()

            raise DatabaseError(
                f"Database execution failed: {exc}"
            ) from exc

    def fetch_one(
        self,
        query: str,
        parameters: tuple[Any, ...] = (),
    ) -> sqlite3.Row | None:
        """
        Execute a SELECT query and return one row.
        """

        try:
            cursor = self._connection.execute(
                query,
                parameters,
            )

            return cursor.fetchone()  # type: ignore[no-any-return]

        except sqlite3.Error as exc:
            raise DatabaseError(
                f"Database query failed: {exc}"
            ) from exc

    def fetch_all(
        self,
        query: str,
        parameters: tuple[Any, ...] = (),
    ) -> list[sqlite3.Row]:
        """
        Execute a SELECT query and return all rows.
        """

        try:
            cursor = self._connection.execute(
                query,
                parameters,
            )

            return cursor.fetchall()

        except sqlite3.Error as exc:
            raise DatabaseError(
                f"Database query failed: {exc}"
            ) from exc

    def execute_many(
        self,
        query: str,
        parameters: list[tuple[Any, ...]],
    ) -> None:
        """
        Execute the same statement for multiple parameter sets.
        """

        try:
            self._connection.executemany(
                query,
                parameters,
            )

            self._connection.commit()

        except sqlite3.Error as exc:
            self._connection.rollback()

            raise DatabaseError(
                f"Bulk database operation failed: {exc}"
            ) from exc

    def begin(self) -> None:
        """
        Begin a transaction.
        """

        try:
            self._connection.execute("BEGIN")

        except sqlite3.Error as exc:
            raise DatabaseError(
                f"Failed to begin transaction: {exc}"
            ) from exc

    def commit(self) -> None:
        """
        Commit the active transaction.
        """

        try:
            self._connection.commit()

        except sqlite3.Error as exc:
            raise DatabaseError(
                f"Failed to commit transaction: {exc}"
            ) from exc

    def rollback(self) -> None:
        """
        Roll back the active transaction.
        """

        try:
            self._connection.rollback()

        except sqlite3.Error as exc:
            raise DatabaseError(
                f"Failed to roll back transaction: {exc}"
            ) from exc

    def close(self) -> None:
        """
        Close the database connection.
        """

        try:
            self._connection.close()

            logger.info(
                "Database connection closed."
            )

        except sqlite3.Error as exc:
            raise DatabaseError(
                f"Failed to close database: {exc}"
            ) from exc

    def __enter__(self) -> Database:
        """
        Context manager entry.
        """

        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: Any,
    ) -> None:
        """
        Context manager exit.
        """

        self.close()