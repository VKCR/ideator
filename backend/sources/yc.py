"""Y Combinator's company directory, read from a public JSON copy updated every day.

The copy is maintained at https://github.com/yc-oss/api.
"""

import json
from collections.abc import Iterable
from datetime import UTC, date, datetime

import httpx
from pydantic import BaseModel, TypeAdapter

from config import get_config
from sources.base import Company, ScrapedItem

API = "https://yc-oss.github.io/api"
SEASONS = ("winter", "spring", "summer", "fall")


class _Batch(BaseModel):
    api: str


class _Meta(BaseModel):
    batches: dict[str, _Batch]


class _Company(BaseModel):
    """The fields to keep. The others are left out because they are clutter, such as the logo, or
    because they change without saying anything new, such as the team size."""

    name: str
    former_names: list[str] = []
    website: str | None = None
    batch: str
    status: str
    one_liner: str | None = None
    long_description: str | None = None
    all_locations: str | None = None
    regions: list[str] = []
    industry: str | None = None
    subindustry: str | None = None
    tags: list[str] = []
    stage: str | None = None


class _Listing(_Company):
    url: str
    launched_at: int | None = None


def latest_batches(names: Iterable[str], today: date, count: int) -> list[str]:
    """The most recent batches, such as "fall-2026", leaving out those listed ahead of time."""
    current = (today.year, (today.month - 1) // 3)
    started = []
    for name in names:
        season, _, year = name.partition("-")
        if season in SEASONS and year.isdigit():
            batch = (int(year), SEASONS.index(season))
            if batch <= current:
                started.append((batch, name))
    return [name for _, name in sorted(started, reverse=True)[:count]]


class YCombinator:
    name = "yc"
    label = "Y Combinator"
    description = "Companies from the most recent batches of the accelerator's directory."

    def fetch(self, client: httpx.Client) -> Iterable[ScrapedItem]:
        meta = _Meta.model_validate_json(_get(client, f"{API}/meta.json"))
        today = datetime.now(UTC).date()
        batches = latest_batches(meta.batches, today, get_config().sources.yc.batches)
        if not batches:
            raise ValueError("No batch found: the directory's format may have changed")
        for batch in batches:
            page = _get(client, meta.batches[batch].api)
            for listing in TypeAdapter(list[_Listing]).validate_json(page):
                if listing.status != "Inactive":
                    yield _to_item(listing)


def _get(client: httpx.Client, url: str) -> bytes:
    return client.get(url).raise_for_status().content


def _to_item(listing: _Listing) -> ScrapedItem:
    content = listing.model_dump(include=set(_Company.model_fields))
    return ScrapedItem(
        url=listing.url,
        content=json.dumps(content, ensure_ascii=False, indent=2),
        company=Company(
            name=listing.name, website=listing.website, aliases=tuple(listing.former_names)
        ),
        published_at=(
            datetime.fromtimestamp(listing.launched_at, UTC) if listing.launched_at else None
        ),
    )
