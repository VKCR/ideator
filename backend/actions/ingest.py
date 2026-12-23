"""Ingest: scrape the sources, match what they return to startups and write their profiles.

Given the address of a page, only that page is ingested."""

import asyncio
import logging
from dataclasses import dataclass, field
from typing import Annotated, Any

import httpx
from pydantic import AfterValidator, BaseModel, ConfigDict, HttpUrl, ValidationError
from sqlalchemy import select

from actions.base import Outcome, RunContext
from actions.identify import identify
from actions.matching import Matcher
from actions.pasted import ingest_page
from actions.profiles import compute_embeddings, write_profiles
from config import max_profiles
from db.models import RawItem, SourceSetting, now
from errors import RunError
from llm import CallError, for_each
from sources import SOURCES
from sources.base import ScrapedItem, Source, new_client
from sources.webpage import WebPage, clean_address

logger = logging.getLogger(__name__)

# The progress once each step is done. Writing profiles takes much longer than the others.
SCRAPED = 0.05
IDENTIFIED = 0.25
PROFILES_WRITTEN = 0.95


def _clean(url: HttpUrl) -> HttpUrl:
    if url.username or url.password:
        raise ValueError("The address must not contain a password")
    return HttpUrl(clean_address(str(url)))


class Params(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # The page to ingest instead of the sources.
    url: Annotated[HttpUrl, AfterValidator(_clean)] | None = None


@dataclass
class _Counts:
    new: int = 0
    changed: int = 0
    unchanged: int = 0
    # Those among the new ones that are not about a single company.
    unmatched: int = 0
    # Why the company of some articles could not be found.
    failures: list[str] = field(default_factory=list)

    def __str__(self) -> str:
        text = f"{self.new} new, {self.changed} changed and {self.unchanged} unchanged items"
        if self.unmatched:
            text += f", {self.unmatched} not about one company"
        if self.failures:
            text += f", {len(self.failures)} not identified (first one: {self.failures[0][:300]})"
        return text


# The new items whose company is not known yet, with the name of their source, by URL.
_Unidentified = dict[str, tuple[str, ScrapedItem]]


def run(context: RunContext, params: dict[str, Any]) -> Outcome:
    url = Params.model_validate(params).url
    if url:
        return ingest_page(context, str(url))
    switched_off = set(
        context.session.scalars(select(SourceSetting.name).where(~SourceSetting.enabled))
    )
    sources = [source for name, source in SOURCES.items() if name not in switched_off]
    if not sources:
        return Outcome("Every source is switched off", skipped=True)

    counts = _Counts()
    failures = []
    unidentified: _Unidentified = {}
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
            _save(context, source, items, counts, unidentified)

    scraping_error = "Could not scrape " + "; ".join(failures)
    try:
        results = asyncio.run(_write(context, unidentified, counts))
    except RunError as error:
        if failures:
            raise RunError(f"{scraping_error}. {error}") from error
        raise
    if failures:
        context.report(1, ", ".join(results))
        raise RunError(scraping_error)
    return Outcome(", ".join(results))


async def _write(context: RunContext, unidentified: _Unidentified, counts: _Counts) -> list[str]:
    start = SCRAPED
    if unidentified:
        await _identify(context, unidentified, counts)
        start = IDENTIFIED
    results = [str(counts), str(await write_profiles(context, start, PROFILES_WRITTEN))]
    context.report(PROFILES_WRITTEN, "Computing embeddings")
    if problem := await compute_embeddings(context):
        results.append(problem)
    return results


async def _identify(context: RunContext, unidentified: _Unidentified, counts: _Counts) -> None:
    """Find the company of each article, then save it and link it to its startup.

    An article about no company in particular is saved too, so that it is not paid for again. One
    that fails is not, so the next ingestion tries again.
    """
    session = context.session
    matcher = Matcher(session)
    articles = list(unidentified.values())[: max_profiles()]
    done = 0

    async def find(article: tuple[str, ScrapedItem]) -> None:
        nonlocal done
        source, scraped = article
        page = WebPage(scraped.url, scraped.content, scraped.links)
        try:
            company = await identify(context, page)
        except CallError as error:
            logger.warning("Could not identify the company of %s: %s", scraped.url, error)
            counts.failures.append(f"{scraped.url}: {error}")
        else:
            item = _new_item(source, scraped)
            session.add(item)
            if company:
                item.startups.append(matcher.match(company))
            else:
                counts.unmatched += 1
            counts.new += 1
        done += 1
        context.report(
            SCRAPED + (IDENTIFIED - SCRAPED) * done / len(articles),
            f"Identifying companies: {done} of {len(articles)}",
        )

    context.report(SCRAPED, f"Identifying companies: 0 of {len(articles)}")
    await for_each(articles, find)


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


def _new_item(source: str, scraped: ScrapedItem) -> RawItem:
    return RawItem(
        source=source,
        url=scraped.url,
        content=scraped.content,
        published_at=scraped.published_at,
        updated_at=now(),
    )


def _save(
    context: RunContext,
    source: Source,
    scraped_items: list[ScrapedItem],
    counts: _Counts,
    unidentified: _Unidentified,
) -> None:
    """Save the items of a source, all at once, and link the new ones to their startup.

    The new ones whose company is not known are added to `unidentified` instead.
    """
    session = context.session
    saved = {item.url: item for item in session.scalars(select(RawItem))}
    matcher = Matcher(session)
    for scraped in scraped_items:
        item = saved.get(scraped.url)
        if item is None and not scraped.active:
            continue
        if item is None:
            if scraped.company is None:
                unidentified.setdefault(scraped.url, (source.name, scraped))
                continue
            item = _new_item(source.name, scraped)
            startup = matcher.match(scraped.company)
            startup.active = True
            item.startups.append(startup)
            session.add(item)
            saved[scraped.url] = item
            counts.new += 1
            continue
        # A page pasted before the source covered it now belongs to the source.
        item.source = source.name
        if item.content != scraped.content:
            item.content = scraped.content
            item.published_at = scraped.published_at
            item.updated_at = now()
            if scraped.company:
                for startup in item.startups:
                    matcher.update(startup, scraped.company)
                    startup.active = scraped.active
            counts.changed += 1
        else:
            counts.unchanged += 1
    session.commit()
