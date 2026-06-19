"""
Incident fingerprint generation.

A fingerprint uniquely identifies a runtime error so that duplicate
incidents are not repeatedly processed.

The fingerprint is deterministic and is generated from normalized
error information.
"""

from __future__ import annotations

import hashlib
import re

from exceptions import FingerprintError
from models import ParsedError


class FingerprintGenerator:
    """
    Generates deterministic fingerprints for parsed runtime errors.
    """

    _WHITESPACE_PATTERN = re.compile(r"\s+")

    @classmethod
    def generate(
        cls,
        error: ParsedError,
    ) -> str:
        """
        Generate a SHA-256 fingerprint for a parsed runtime error.

        Parameters
        ----------
        error:
            Parsed runtime error.

        Returns
        -------
        str
            SHA-256 hexadecimal fingerprint.

        Raises
        ------
        FingerprintError
            If fingerprint generation fails.
        """

        try:
            payload = "\n".join(
                [
                    cls._normalize(error.error_type),
                    cls._normalize(error.source_file or ""),
                    str(error.source_line or ""),
                ]
            )

            return hashlib.sha256(
                payload.encode("utf-8")
            ).hexdigest()

        except Exception as exc:
            raise FingerprintError(
                f"Unable to generate fingerprint: {exc}"
            ) from exc

    @classmethod
    def _normalize(
        cls,
        value: str,
    ) -> str:
        """
        Normalize a string before fingerprint generation.
        """

        value = value.strip()

        value = cls._WHITESPACE_PATTERN.sub(
            " ",
            value,
        )

        return value.lower()