"""Starts the worker: uv run python -m worker"""

import logging
import signal
import sys
import time

from config import database_path
from db.session import check_schema
from worker.lock import AlreadyRunning, single_worker
from worker.runner import execute_next_run, fail_interrupted_runs

POLL_SECONDS = 1

logger = logging.getLogger("worker")


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    # Stop as with Ctrl+C, so that the current run is marked as interrupted.
    signal.signal(signal.SIGTERM, signal.default_int_handler)

    path = database_path()
    check_schema()
    try:
        with single_worker(path):
            fail_interrupted_runs()
            logger.info("Worker started on %s", path)
            while True:
                if not execute_next_run():
                    time.sleep(POLL_SECONDS)
    except AlreadyRunning as error:
        sys.exit(str(error))
    except KeyboardInterrupt:
        logger.info("Worker stopped")


if __name__ == "__main__":
    main()
