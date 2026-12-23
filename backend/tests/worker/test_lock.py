from pathlib import Path

import pytest

from worker.lock import AlreadyRunning, single_worker


def test_one_worker_per_database(tmp_path: Path) -> None:
    database = tmp_path / "a.db"
    with single_worker(database):
        with pytest.raises(AlreadyRunning, match="a.db"), single_worker(database):
            pass
        with single_worker(tmp_path / "b.db"):
            pass
    with single_worker(database):
        pass
