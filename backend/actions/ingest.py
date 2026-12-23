"""Ingest: scrape the sources, match what they return to startups and write their profiles."""

import asyncio
import logging
from dataclasses import dataclass
from typing import Any

import httpx
from pydantic import BaseModel, ConfigDict, ValidationError
from sqlalchemy import select

from actions.base import Outcome, RunContext
from actions.matching import Matcher
from actions.profiles import compute_embeddings, write_profiles
from db.models import RawItem, SourceSetting, now
from errors import RunError
from sources import SOURCES
from sources.base import ScrapedItem, Source, new_client

logger = logging.getLogger(__name__)

# The share of the progress given to scraping. Writing profiles takes much longer.
SCRAPED = 0.05
PROFILES_WRITTEN = 0.95


class Params(BaseModel):
    model_config = ConfigDict(extra="forbid")


@dataclass
class _Counts:
    new: int = 0
    changed: int = 0
    unchanged: int = 0

    def __str__(self) -> str:
        return f"{self.new} new, {self.changed} changed and {self.unchanged} unchanged items"


def run(context: RunContext, params: dict[str, Any]) -> Outcome:
    Params.model_validate(params)
    switched_off = set(
        context.session.scalars(select(SourceSetting.name).where(~SourceSetting.enabled))
    )
    sources = [source for name, source in SOURCES.items() if name not in switched_off]
    if not sources:
        return Outcome("Every source is switched off", skipped=True)

    counts = _Counts()
    failures = []
    with new_client() as client:
        for index, source in enumerate(sources):
            context.report(SCRAPED * index / len(sources), f"Scraping {source.label}")
            try:
                items = list(source.fetch(client))
            except (httpx.HTTPError, ValueError) as error:
                # The other sources can still be scraped.
                logger.exception("Could not scrape %s", source.name)
                failures.append(f"{source.label}: {_explain(error)}")
                continue
            _save(context, source, items, counts)

    scraping_error = "Could not scrape " + "; ".join(failures)
    try:
        results = [str(counts), *asyncio.run(_write(context))]
    except RunError as error:
        if failures:
            raise RunError(f"{scraping_error}. {error}") from error
        raise
    if failures:
        context.report(1, ", ".join(results))
        raise RunError(scraping_error)
    return Outcome(", ".join(results))


async def _write(context: RunContext) -> list[str]:
    results = [await write_profiles(context, SCRAPED, PROFILES_WRITTEN)]
    context.report(PROFILES_WRITTEN, "Computing embeddings")
    if problem := await compute_embeddings(context):
        results.append(problem)
    return results


def _explain(error: Exception) -> str:
    if not isinstance(error, ValidationError):
        return str(error)
    # The full text lists every invalid value, which can be thousands of lines.
    first = error.errors(include_input=False, include_url=False)[0]
    place = ".".join(str(part) for part in first["loc"])
    return (
        f"its format may have changed ({error.error_count()} invalid values, "
        f"starting with {place}: {first['msg']})"
    )


def _save(
    context: RunContext, source: Source, scraped_items: list[ScrapedItem], counts: _Counts
) -> None:
    """Save the items of a source, all at once, and link the new ones to their startup."""
    session = context.session
    saved = {item.url: item for item in session.scalars(select(RawItem))}
    matcher = Matcher(session)
    for scraped in scraped_items:
        item = saved.get(scraped.url)
        if item is None and not scraped.active:
            continue
        if item is None:
            item = RawItem(
                source=source.name,
                url=scraped.url,
                content=scraped.content,
                published_at=scraped.published_at,
                updated_at=now(),
            )
            startup = matcher.match(scraped.company)
            startup.active = True
            item.startups.append(startup)
            session.add(item)
            saved[scraped.url] = item
            counts.new += 1
        elif item.content != scraped.content:
            item.content = scraped.content
            item.published_at = scraped.published_at
            item.updated_at = now()
            for startup in item.startups:
                matcher.update(startup, scraped.company)
                startup.active = scraped.active
            counts.changed += 1
        else:
            counts.unchanged += 1
    session.commit()
