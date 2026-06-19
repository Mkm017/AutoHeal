"""
AutoHeal AI entry point.
"""

from __future__ import annotations

from logger import logger
from orchestrator.scheduler import Scheduler
from orchestrator.workflow import Workflow


def main() -> int:
    """
    Start AutoHeal AI.
    """

    logger.info("Starting AutoHeal AI.")

    try:
        with Workflow() as workflow:
            scheduler = Scheduler(workflow)
            scheduler.start()

    except KeyboardInterrupt:
        logger.info("Shutdown requested by user.")

    except Exception:
        logger.exception("AutoHeal AI terminated unexpectedly.")
        return 1

    logger.info("AutoHeal AI stopped.")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())