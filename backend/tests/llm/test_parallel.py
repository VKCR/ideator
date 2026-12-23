import asyncio

import pytest

from errors import RunError
from llm.parallel import CONCURRENCY, for_each


def test_every_item_is_done_several_at_a_time() -> None:
    done, running, most = [], 0, 0

    async def work(item: int) -> None:
        nonlocal running, most
        running += 1
        most = max(most, running)
        await asyncio.sleep(0)
        running -= 1
        done.append(item)

    asyncio.run(for_each(range(30), work))
    assert sorted(done) == list(range(30))
    assert most == CONCURRENCY


def test_an_error_lets_the_work_under_way_finish() -> None:
    started, finished = [], []

    async def work(item: int) -> None:
        started.append(item)
        if item == 0:
            raise RunError("stop")
        await asyncio.sleep(0.01)
        finished.append(item)

    with pytest.raises(RunError, match="stop"):
        asyncio.run(for_each(range(30), work))
    assert len(started) <= CONCURRENCY
    assert finished == started[1:]
