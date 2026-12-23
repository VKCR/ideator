"""Ingest a page pasted by the user: find which company it is about, then write its profile."""

import asyncio

from sqlalchemy import select

from actions.base import Outcome, RunContext
from actions.identify import identify
from actions.matching import Matcher
from actions.profiles import compute_embeddings, write_profiles
from db.models import RawItem, Startup, now
from errors import RunError
from llm import CallError
from sources import SOURCES
from sources.base import Company
from sources.webpage import WebPage, fetch_page, new_page_client

# The name of this source in the database. It is not a plug-in, so it isn't in the registry.
MANUAL = "manual"


def ingest_page(context: RunContext, url: str) -> Outcome:
    if outcome := _already_covered(context, url):
        return outcome
    context.report(0, "Reading the page")
    with new_page_client() as client:
        page = fetch_page(client, url)
    # The address can change on the way, such as from http to https.
    if outcome := _already_covered(context, page.url):
        return outcome
    return asyncio.run(_ingest(context, page))


async def _ingest(context: RunContext, page: WebPage) -> Outcome:
    context.report(0.1, "Identifying the company")
    startup = await _save(context, page)
    written = await write_profiles(context, 0.4, 0.9, only=startup)
    if written.failures:
        raise RunError(f"Could not write the profile of {written.failures[0]}")
    context.report(0.9, "Computing embeddings")
    problem = await compute_embeddings(context)
    message = f"{startup.name}: " + ("profile written" if written.count else "nothing has changed")
    return Outcome(f"{message}, {problem}" if problem else message)


async def _save(context: RunContext, page: WebPage) -> Startup:
    session = context.session
    item = _find(context, page.url)
    if item is None:
        company = await _identify(context, page)
        item = RawItem(
            source=MANUAL,
            url=page.url,
            content=page.content,
            published_at=page.published_at,
            updated_at=now(),
        )
        item.startups.append(Matcher(session).match(company))
        session.add(item)
    elif not item.startups:
        # The content stays as the source gives it, or it would seem to change at each ingestion.
        company = await _identify(context, page)
        item.startups.append(Matcher(session).match(company))
        # The article is new to this startup, whose profile must be written again.
        item.updated_at = now()
    elif item.content != page.content:
        item.content = page.content
        item.published_at = page.published_at
        item.updated_at = now()
    session.commit()
    return item.startups[0]


async def _identify(context: RunContext, page: WebPage) -> Company:
    try:
        company = await identify(context, page)
    except CallError as error:
        raise RunError(f"Could not identify the company: {error}") from error
    if company is None:
        raise RunError(f"{page.url} doesn't seem to be about one company")
    return company


def _find(context: RunContext, url: str) -> RawItem | None:
    return context.session.scalar(select(RawItem).where(RawItem.url == url))


def _already_covered(context: RunContext, url: str) -> Outcome | None:
    """A page that a source already scrapes is left to it."""
    item = _find(context, url)
    # When no company was found in an article, pasting it asks to look again.
    if item is None or item.source == MANUAL or not item.startups:
        return None
    source = SOURCES.get(item.source)
    label = source.label if source else item.source
    names = ", ".join(startup.name for startup in item.startups)
    return Outcome(f"{names} already comes from {label}", True)
