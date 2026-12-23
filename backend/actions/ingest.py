"""Ingest: scrape the sources and match what they return to startups."""

import logging
from dataclasses import dataclass
from typing import Any

import httpx
from pydantic import BaseModel, ConfigDict, ValidationError
from sqlalchemy import select

from actions.base import ActionError, Outcome, RunContext
from actions.matching import Matcher
from db.models import RawItem, SourceSetting, now
from sources import SOURCES
from sources.base import ScrapedItem, Source, new_client

logger = logging.getLogger(__name__)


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
            context.report(index / len(sources), f"Scraping {source.label}")
            try:
                items = list(source.fetch(client))
            except (httpx.HTTPError, ValueError) as error:
                # The other sources can still be scraped.
                logger.exception("Could not scrape %s", source.name)
                failures.append(f"{source.label}: {_explain(error)}")
                continue
            _save(context, source, items, counts)
    context.report(1, str(counts))
    if failures:
        raise ActionError("Could not scrape " + "; ".join(failures))
    return Outcome(str(counts))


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
        if item is None:
            item = RawItem(
                source=source.name,
                url=scraped.url,
                content=scraped.content,
                published_at=scraped.published_at,
                updated_at=now(),
            )
            item.startups.append(matcher.match(scraped.company))
            session.add(item)
            saved[scraped.url] = item
            counts.new += 1
        elif item.content != scraped.content:
            item.content = scraped.content
            item.published_at = scraped.published_at
            item.updated_at = now()
            for startup in item.startups:
                matcher.update(startup, scraped.company)
            counts.changed += 1
        else:
            counts.unchanged += 1
    session.commit()
