"""Ingests articles, whose company is found by a model."""

from dataclasses import replace
from datetime import UTC, datetime
from typing import Any

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from actions import ingest
from actions.base import Outcome, RunContext
from db.models import Action, RawItem, Run, Startup, now
from errors import RunError
from sources.base import ScrapedItem
from tests.actions.test_ingest import FakeSource
from tests.fakes import FakeModels
from tests.samples import PROFILE

ARTICLE = ScrapedItem(
    "https://news.test/acme",
    "Acme raises 5 million",
    None,
    datetime(2026, 12, 1, tzinfo=UTC),
    links=("https://acme.com/about", "https://investor.test"),
)
FOLLOW_UP = replace(ARTICLE, url="https://news.test/acme-2", content="Acme raises again")
ROUND_UP = replace(ARTICLE, url="https://news.test/week", content="Ten rounds this week")


@pytest.fixture
def identities(models: FakeModels) -> dict[str, Any]:
    """What the model says of each article, by address."""
    acme = {"name": "Acme", "website": "acme.com"}
    identities: dict[str, Any] = {
        ARTICLE.url: acme,
        FOLLOW_UP.url: acme,
        ROUND_UP.url: {"name": None, "website": None},
    }

    def answer(prompt: str) -> dict[str, Any]:
        if not prompt.startswith("Address: "):
            return PROFILE
        return identities[prompt.partition("\n")[0].removeprefix("Address: ")]

    models.answer = answer
    models.cost = 0.01
    return identities


@pytest.fixture
def ingest_articles(session: Session, monkeypatch: pytest.MonkeyPatch, identities):
    def run(*items: ScrapedItem) -> Outcome:
        monkeypatch.setattr(ingest, "SOURCES", {"news": FakeSource("news", *items)})
        record = Run(action=Action.INGEST, params={})
        session.add(record)
        session.commit()
        return ingest.run(RunContext(session, record), {})

    return run


def test_articles_about_one_company_feed_one_startup(session: Session, ingest_articles) -> None:
    outcome = ingest_articles(ARTICLE, FOLLOW_UP)
    assert outcome.message == "2 new, 0 changed and 0 unchanged items, 1 profile written"
    [acme] = session.scalars(select(Startup))
    assert (acme.name, acme.domain, acme.active) == ("Acme", "acme.com", True)
    assert {(item.source, item.url, item.published_at) for item in acme.items} == {
        ("news", ARTICLE.url, ARTICLE.published_at),
        ("news", FOLLOW_UP.url, ARTICLE.published_at),
    }


def test_an_article_enriches_a_known_startup(
    session: Session, ingest_articles, models: FakeModels
) -> None:
    listing = RawItem(source="yc", url="https://yc.test/acme", content="From YC", updated_at=now())
    acme = Startup(name="ACME Inc.", domain="acme.com", items=[listing], updated_at=now())
    session.add(acme)
    session.commit()
    ingest_articles(ARTICLE)
    assert (acme.name, acme.funding_stage) == ("ACME Inc.", PROFILE["funding_stage"])
    assert "From YC" in models.prompts[-1]
    assert "raises 5 million" in models.prompts[-1]


def test_an_article_does_not_reopen_a_closed_startup(session: Session, ingest_articles) -> None:
    acme = Startup(name="Acme", domain="acme.com", active=False)
    session.add(acme)
    session.commit()
    ingest_articles(ARTICLE)
    assert len(acme.items) == 1
    assert not acme.active


def test_an_article_about_no_company_is_paid_for_once(
    session: Session, ingest_articles, models: FakeModels
) -> None:
    outcome = ingest_articles(ROUND_UP)
    assert outcome.message == (
        "1 new, 0 changed and 0 unchanged items, 1 not about one company, 0 profiles written"
    )
    assert not session.scalars(select(Startup)).all()
    assert len(models.prompts) == 1

    ingest_articles(ROUND_UP)
    ingest_articles(replace(ROUND_UP, content="Eleven rounds this week"))
    assert len(models.prompts) == 1
    assert session.scalars(select(RawItem.content)).all() == ["Eleven rounds this week"]


def test_an_article_that_changes_is_not_identified_again(
    session: Session, ingest_articles, models: FakeModels
) -> None:
    ingest_articles(ARTICLE)
    models.prompts.clear()
    outcome = ingest_articles(replace(ARTICLE, content="Acme raises 6 million"))
    assert outcome.message == "0 new, 1 changed and 0 unchanged items, 1 profile written"
    [prompt] = models.prompts
    assert "raises 6 million" in prompt


def test_a_failed_identification_is_tried_again(
    session: Session, ingest_articles, identities
) -> None:
    identity = identities[ARTICLE.url]
    identities[ARTICLE.url] = {"name": "x" * 1000}
    outcome = ingest_articles(ARTICLE, ROUND_UP)
    assert "1 new" in outcome.message
    assert f"1 not identified (first one: {ARTICLE.url}" in outcome.message
    assert session.scalars(select(RawItem.url)).all() == [ROUND_UP.url]

    identities[ARTICLE.url] = identity
    ingest_articles(ARTICLE, ROUND_UP)
    assert session.scalars(select(Startup.name)).all() == ["Acme"]


def test_what_was_identified_before_the_spending_cap_is_kept(
    session: Session, ingest_articles, models: FakeModels
) -> None:
    models.cost = 100
    with pytest.raises(RunError, match="spending cap"):
        ingest_articles(ARTICLE)
    assert session.scalars(select(Startup.name)).all() == ["Acme"]

    models.cost = 0.01
    models.prompts.clear()
    assert ingest_articles(ARTICLE).message.endswith("1 profile written")
    assert len(models.prompts) == 1


def test_a_small_check_identifies_few_articles(
    session: Session, ingest_articles, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("IDEATOR_MAX_PROFILES", "1")
    ingest_articles(ARTICLE, FOLLOW_UP)
    assert session.scalars(select(RawItem.url)).all() == [ARTICLE.url]
