"""Text search in lists."""

from collections.abc import Callable

from sqlalchemy import ColumnElement, and_, or_, true
from sqlalchemy.orm import InstrumentedAttribute


def matches(
    q: str,
    *columns: InstrumentedAttribute[str] | InstrumentedAttribute[str | None],
    also: Callable[[str], ColumnElement[bool]] | None = None,
) -> ColumnElement[bool]:
    """Whether each word of the search appears in one of the columns, whatever the case.

    `also` gives another place to look for a word.
    """
    return and_(
        true(),
        *(
            or_(
                *(column.icontains(word, autoescape=True) for column in columns),
                *([also(word)] if also else []),
            )
            for word in q.split()
        ),
    )
