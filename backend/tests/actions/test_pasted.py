from dataclasses import replace
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from typing import Any

import pytest
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from actions import ingest, pasted
from actions.base import Outcome, RunContext
from actions.identify import is_on_page
from db.models import Action, RawItem, Run, Startup, now
from errors import RunError
from sources.base import Company, ScrapedItem
from sources.webpage import WebPage
from tests.fakes import FakeModels
from tests.samples import PROFILE

PAGE = WebPage(
    "https://news.test/acme-raises",
    "Acme raises money. Read more on acme.com, not on initrode.com.br",
    ("https://www.globex.com/about", "https://github.com/acme"),
)


@pytest.fixture
def pages(monkeypatch: pytest.MonkeyPatch) -> dict[str, WebPage]:
    """The pages online, by the address pasted."""
    online = {PAGE.url: PAGE}
    monkeypatch.setattr(pasted, "fetch_page", lambda client, url: online[url])
    return online


@pytest.fixture
def identity(models: FakeModels) -> dict[str, Any]:
    """What the model says the company is."""
    identity: dict[str, Any] = {"name": "Acme", "website": "https://www.acme.com"}
    models.answer = lambda prompt: identity if prompt.startswith("Address:") else PROFILE
    return identity


def paste(session: Session, url: str = PAGE.url) -> Outcome:
    record = Run(action=Action.INGEST, params={})
    session.add(record)
    session.commit()
    return ingest.run(RunContext(session, record), {"url": url})


def test_a_pasted_page_creates_a_startup(session: Session, pages, identity) -> None:
    pending = Startup(name="Pending")
    session.add(pending)
    assert paste(session) == Outcome("Acme: profile written")
    acme = session.scalars(select(Startup).where(Startup.name == "Acme")).one()
    assert (acme.domain, acme.one_liner) == ("acme.com", PROFILE["one_liner"])
    assert acme.embedding
    [item] = acme.items
    assert (item.source, item.url, item.content) == ("manual", PAGE.url, PAGE.content)
    # Only the pasted startup is paid for.
    assert pending.updated_at is None


def test_a_page_about_a_known_startup_enriches_it(
    session: Session, pages, identity, models: FakeModels
) -> None:
    item = RawItem(source="yc", url="https://yc.test/acme", content="From YC", updated_at=now())
    acme = Startup(name="ACME Inc.", domain="acme.com", items=[item], updated_at=now())
    session.add(acme)
    session.commit()
    paste(session)
    assert len(acme.items) == 2
    assert acme.name == "ACME Inc."
    assert "From YC" in models.prompts[-1]
    assert "raises money" in models.prompts[-1]


def test_a_page_pasted_again_is_paid_for_only_if_it_changed(
    session: Session, pages, identity, models: FakeModels
) -> None:
    paste(session)
    calls = len(models.prompts)
    assert paste(session) == Outcome("Acme: nothing has changed")
    assert len(models.prompts) == calls

    published_at = datetime(2026, 1, 2, tzinfo=UTC)
    pages[PAGE.url] = replace(PAGE, content="Acme raises more money", published_at=published_at)
    assert paste(session) == Outcome("Acme: profile written")
    # The company is already known, so only its profile is written.
    assert len(models.prompts) == calls + 1
    [item] = session.scalars(select(RawItem))
    assert (item.content, item.published_at) == ("Acme raises more money", published_at)


@pytest.mark.parametrize("pasted_url", ["https://yc.test/acme", "http://yc.test/acme"])
def test_a_page_that_a_source_covers_is_left_to_it(
    session: Session, pages, models: FakeModels, pasted_url: str
) -> None:
    item = RawItem(source="yc", url="https://yc.test/acme", content="From YC", updated_at=now())
    session.add(Startup(name="Acme", items=[item]))
    session.commit()
    pages["http://yc.test/acme"] = replace(PAGE, url="https://yc.test/acme")
    outcome = paste(session, pasted_url)
    assert outcome == Outcome("Acme already comes from Y Combinator", skipped=True)
    assert item.content == "From YC"
    assert not models.prompts


def test_pasting_an_article_where_no_company_was_found_looks_again(
    session: Session, pages, identity
) -> None:
    item = RawItem(source="yc", url=PAGE.url, content="From the feed", updated_at=now())
    session.add(item)
    session.commit()
    identity["name"] = None
    with pytest.raises(RunError, match="about one company"):
        paste(session)

    identity["name"] = "Acme"
    assert paste(session) == Outcome("Acme: profile written")
    assert [startup.name for startup in item.startups] == ["Acme"]
    assert (item.source, item.content) == ("yc", "From the feed")
    assert paste(session).skipped


def test_an_article_linked_later_updates_the_profile_of_a_known_startup(
    session: Session, pages, identity, models: FakeModels
) -> None:
    saved_at = now() - timedelta(days=3)
    article = RawItem(source="yc", url=PAGE.url, content="From the feed", updated_at=saved_at)
    acme = Startup(name="Acme", domain="acme.com", updated_at=now() - timedelta(days=1))
    session.add_all([article, acme])
    session.commit()
    assert paste(session) == Outcome("Acme: profile written")
    assert acme.items == [article]
    assert "From the feed" in models.prompts[-1]


@pytest.mark.parametrize("name", [None, "", "N/A", "Unknown", "None", "-"])
def test_a_page_about_no_company(session: Session, pages, identity, name: str | None) -> None:
    identity["name"] = name
    with pytest.raises(RunError, match="about one company"):
        paste(session)
    assert not session.scalars(select(RawItem)).all()


def test_a_website_that_the_page_does_not_confirm_is_dropped(
    session: Session, pages, identity
) -> None:
    initech = Startup(name="Initech", domain="initech.com")
    session.add(initech)
    session.commit()
    identity["website"] = "https://initech.com"
    paste(session)
    acme = session.scalars(select(Startup).where(Startup.name == "Acme")).one()
    assert acme.domain is None
    assert not initech.items


def test_a_page_that_a_source_lists_later_is_left_to_it(
    session: Session, pages, identity, models: FakeModels, monkeypatch: pytest.MonkeyPatch
) -> None:
    paste(session)
    listing = ScrapedItem(PAGE.url, "From the directory", Company("Acme", "acme.com"))
    source = SimpleNamespace(name="yc", label="Y Combinator", fetch=lambda client: [listing])
    monkeypatch.setattr(ingest, "SOURCES", {"yc": source})
    record = Run(action=Action.INGEST, params={})
    session.add(record)
    session.commit()
    ingest.run(RunContext(session, record), {})
    calls = len(models.prompts)
    assert paste(session).skipped
    assert len(models.prompts) == calls
    assert session.scalars(select(RawItem.content)).all() == ["From the directory"]


def test_a_closed_startup_gets_its_profile_when_asked_for(
    session: Session, pages, identity
) -> None:
    acme = Startup(name="Acme", active=False)
    session.add(acme)
    session.commit()
    paste(session)
    assert acme.updated_at
    assert not acme.active


def test_a_failed_profile_fails_the_run(
    session: Session, pages, identity, models: FakeModels
) -> None:
    models.answer = lambda prompt: identity if prompt.startswith("Address:") else {}
    with pytest.raises(RunError, match="Could not write the profile of Acme"):
        paste(session)
    # Pasting the page again completes the work.
    models.answer = lambda prompt: PROFILE
    assert paste(session) == Outcome("Acme: profile written")


@pytest.mark.parametrize(
    ("website", "expected"),
    [
        ("acme.com", True),
        ("https://www.globex.com", True),
        ("news.test", True),
        ("initech.com", False),
        ("me.com", False),
        ("github.com", False),
        (None, False),
        ("globex.co", False),
        ("initrode.com", False),
    ],
)
def test_websites_must_come_from_the_page(website: str | None, expected: bool) -> None:
    assert is_on_page(website, PAGE) == expected


def test_an_accented_website_is_confirmed_by_the_address_or_the_text() -> None:
    assert is_on_page("müller.de", replace(PAGE, url="https://xn--mller-kva.de/"))
    assert is_on_page("https://müller.de", replace(PAGE, content="Müller.de sells anvils"))
    assert not is_on_page("https://xn--99999999999.de", PAGE)


@pytest.mark.parametrize("url", ["ftp://a.com", "acme", "https://user:secret@acme.com"])
def test_invalid_addresses(url: str) -> None:
    with pytest.raises(ValidationError):
        ingest.Params.model_validate({"url": url})


@pytest.mark.parametrize(
    ("end", "kept"),
    [
        ("#team", ""),
        ("?utm_source=x&utm_medium=y#team", ""),
        ("?id=1&utm_source=x&page=a%20b", "?id=1&page=a%20b"),
    ],
)
def test_what_does_not_change_the_page_is_ignored(end: str, kept: str) -> None:
    params = ingest.Params.model_validate({"url": f"https://acme.com/about{end}"})
    assert str(params.url) == f"https://acme.com/about{kept}"
