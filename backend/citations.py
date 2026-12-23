"""Citing the pages that a web research found.

A model only sees numbered pages and cites their numbers, so it can't make up an address.
"""

from collections.abc import Iterable
from typing import Annotated

from pydantic import AfterValidator, BaseModel, Field

from llm import FoundPage


def _unique(numbers: list[int]) -> list[int]:
    return list(dict.fromkeys(numbers))


Citations = Annotated[
    list[int],
    AfterValidator(_unique),
    Field(description="Numbers of the pages that support it"),
]
RequiredCitations = Annotated[Citations, Field(min_length=1)]


class CitedPage(BaseModel):
    # The one the model was given.
    number: int
    title: str
    url: str


def number_pages(pages: Iterable[FoundPage]) -> dict[int, FoundPage]:
    return dict(enumerate(pages, 1))


def describe_pages(pages: dict[int, FoundPage]) -> str:
    return "\n\n".join(
        f'<page number="{number}" url="{page.url}">\n{page.title}\n{page.excerpt}\n</page>'
        for number, page in pages.items()
    )


def find_unknown(numbers: Iterable[int], pages: dict[int, FoundPage]) -> str | None:
    """What is wrong with the numbers cited, for the model to correct them."""
    unknown = sorted(set(numbers) - set(pages))
    if unknown:
        return f"There is no page {', '.join(map(str, unknown))}. Cite pages 1 to {len(pages)} only"
    return None


def cite(numbers: Iterable[int], pages: dict[int, FoundPage]) -> list[CitedPage]:
    """The pages cited, in order and once each."""
    return [
        CitedPage(number=number, title=pages[number].title, url=pages[number].url)
        for number in sorted(set(numbers))
    ]
