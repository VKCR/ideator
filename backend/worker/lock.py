"""Makes sure that a database has a single worker."""

import fcntl
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path


class AlreadyRunning(Exception):
    pass


@contextmanager
def single_worker(database: Path) -> Iterator[None]:
    """Hold the database's lock. The system releases it if the worker crashes."""
    with database.with_name(database.name + ".lock").open("w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise AlreadyRunning(f"Another worker is already running on {database}") from None
        yield
