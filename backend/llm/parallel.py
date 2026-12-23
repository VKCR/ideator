"""Several calls at a time."""

import asyncio
from collections.abc import Awaitable, Callable, Iterable

from errors import RunError

CONCURRENCY = 8


async def for_each[T](items: Iterable[T], work: Callable[[T], Awaitable[None]]) -> None:
    """Do the work on every item, several at a time.

    When one of them raises, no other is started, but those under way are finished rather than
    cancelled: they are already paid for.
    """
    remaining = iter(items)
    errors: list[Exception] = []

    async def take_items() -> None:
        for item in remaining:
            try:
                await work(item)
            except Exception as error:
                errors.append(error)
            if errors:
                return

    await asyncio.gather(*(take_items() for _ in range(CONCURRENCY)))
    if errors:
        # The error worded for the user says more than what it may have caused elsewhere.
        raise next((error for error in errors if isinstance(error, RunError)), errors[0])
