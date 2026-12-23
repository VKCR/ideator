"""Reads the articles of a news site from its RSS feed."""

import io
import re
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from typing import Any, ClassVar

import feedparser
import httpx
import trafilatura

from sources.base import ScrapedItem
from sources.webpage import MAX_CHARACTERS, clean_address, links_in

# Far more than the days to cover need, in case the site keeps sending pages.
MAX_PAGES = 200
# Added by WordPress at the end of each article.
FOOTER = re.compile(
    r"\s*The post (?:(?!The post ).){1,300} appeared first on [^.]{1,60}\.?\s*$", re.DOTALL
)


class NewsFeed:
    """A WordPress feed, whose older articles are on numbered pages.

    Its articles don't say in a structured way which company they are about, so the Ingest action
    finds out.
    """

    url: ClassVar[str]
    # The titles of articles about several companies at once.
    round_ups: ClassVar[re.Pattern[str]]

    @property
    def days(self) -> int:
        """How far back to look."""
        raise NotImplementedError

    def fetch(self, client: httpx.Client) -> Iterator[ScrapedItem]:
        oldest = datetime.now(UTC) - timedelta(days=self.days)
        seen: set[str] = set()
        for number in range(1, MAX_PAGES + 1):
            response = client.get(self.url, params={"paged": number} if number > 1 else None)
            if number > 1 and response.status_code == 404:
                return
            # Given bytes, feedparser would first look for a file of that name.
            entries = feedparser.parse(io.BytesIO(response.raise_for_status().content)).entries
            articles = [item for item in map(_to_item, entries) if item]
            if number == 1 and not articles:
                raise ValueError("No article found: the feed's format may have changed")
            items = [item for item in articles if item.url not in seen]
            if not items:
                return
            seen.update(item.url for item in items)
            recent = [item for item in items if item.published_at and item.published_at >= oldest]
            for item in recent:
                if not self.round_ups.search(item.content.partition("\n")[0]):
                    yield item
            if not recent:
                return


def _to_item(entry: Any) -> ScrapedItem | None:
    """The article, or nothing if its title, address or date is missing."""
    title = " ".join(entry.get("title", "").split())
    url = clean_address(entry.get("link", ""))
    published = entry.get("published_parsed")
    if not title or not url.startswith(("http://", "https://")) or not published:
        return None
    # Feeds without the whole article only have a summary.
    html = entry.content[0].value if entry.get("content") else entry.get("summary", "")
    page = f"<html><body>{html}</body></html>"
    text = FOOTER.sub("", trafilatura.html2txt(page)).strip()
    return ScrapedItem(
        url=url,
        content=f"{title}\n\n{text}".strip()[:MAX_CHARACTERS],
        company=None,
        published_at=datetime(*published[:6], tzinfo=UTC),
        links=links_in(url, page),
    )
