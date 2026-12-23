"""What every source has in common."""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

import httpx


@dataclass(frozen=True)
class Company:
    """The company an item describes, as named by its source."""

    name: str
    website: str | None = None
    aliases: tuple[str, ...] = ()


@dataclass(frozen=True)
class ScrapedItem:
    url: str
    content: str
    # Nothing when the source doesn't say. A model then finds it from the content and the links.
    company: Company | None
    published_at: datetime | None = None
    # Whether the company is still in business. If not, the item is saved only if its URL is already
    # known.
    active: bool = True
    # Where the page leads, to confirm the company's website.
    links: tuple[str, ...] = ()


class Source(Protocol):
    name: str
    label: str
    description: str

    def fetch(self, client: httpx.Client) -> Iterable[ScrapedItem]:
        """Scrape the source. Saving what it returns is left to the Ingest action."""
        ...


def new_client() -> httpx.Client:
    return httpx.Client(timeout=30, follow_redirects=True, transport=httpx.HTTPTransport(retries=2))
