"""
Workflow scheduler.

The scheduler periodically triggers the AutoHeal workflow.

Responsibilities:
- Run the workflow at the configured interval.
- Ensure only one workflow execution runs at a time.
- Continue running until interrupted.
"""

from __future__ import annotations

import signal
import threading
import time
from types import FrameType

from config import load_settings
from logger import logger
from orchestrator.workflow import Workflow


class Scheduler:
    """
    Periodically executes the AutoHeal workflow.
    """

    def __init__(
        self,
        workflow: Workflow,
    ) -> None:
        settings = load_settings()

        self._workflow = workflow

        self._interval = (
            settings.autoheal.check_interval_seconds
        )

        self._stop_event = threading.Event()

        self._lock = threading.Lock()

    def start(self) -> None:
        """
        Start the scheduler.
        """

        signal.signal(
            signal.SIGINT,
            self._shutdown,
        )

        signal.signal(
            signal.SIGTERM,
            self._shutdown,
        )

        logger.info(
            "Scheduler started (interval=%s seconds).",
            self._interval,
        )

        while not self._stop_event.is_set():

            started = time.monotonic()

            if self._lock.acquire(
                blocking=False,
            ):
                try:
                    self._workflow.run()

                except Exception:
                    logger.exception(
                        "Workflow execution failed."
                    )

                finally:
                    self._lock.release()

            elapsed = time.monotonic() - started

            sleep_time = max(
                0.0,
                self._interval - elapsed,
            )

            self._stop_event.wait(
                sleep_time,
            )

        logger.info(
            "Scheduler stopped."
        )

    def stop(self) -> None:
        """
        Stop the scheduler.
        """

        self._stop_event.set()

    def _shutdown(
        self,
        signum: int,
        frame: FrameType | None,
    ) -> None:
        """
        Handle process termination.
        """

        logger.info(
            "Received signal %s. Shutting down...",
            signum,
        )

        self.stop()