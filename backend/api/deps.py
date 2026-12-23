"""What the routes have in common."""

from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends, Path, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from db.session import new_session


def _session() -> Iterator[Session]:
    with new_session() as session:
        yield session


SessionDep = Annotated[Session, Depends(_session)]


# The largest integer that SQLite can store.
_MAX_INTEGER = 2**63 - 1

IdPath = Annotated[int, Path(ge=1, le=_MAX_INTEGER)]


class Page[T](BaseModel):
    """One page of a list, with the size of the whole list."""

    items: list[T]
    total: int


class Paging(BaseModel):
    limit: int = Query(50, ge=1, le=200)
    offset: int = Query(0, ge=0, le=_MAX_INTEGER)


PagingDep = Annotated[Paging, Depends()]
