from collections.abc import Iterable
from dataclasses import replace

import httpx
import pytest
from pydantic import BaseModel, TypeAdapter, ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from actions import ingest
from actions.base import ActionError, Outcome, RunContext
from db.models import Action, RawItem, Run, SourceSetting, Startup
from sources.base import Company, ScrapedItem

ACME = ScrapedItem("https://dir.test/acme", "Acme sells anvils", Company("Acme", "acme.com"))
GLOBEX = ScrapedItem("https://dir.test/globex", "Globex ships", Company("Globex", "globex.com"))


class FakeSource:
    description = ""

    def __init__(self, name: str, *items: ScrapedItem, error: Exception | None = None) -> None:
        self.name = name
        self.label = name.title()
        self.items = items
        self.error = error

    def fetch(self, client: httpx.Client) -> Iterable[ScrapedItem]:
        yield from self.items
        if self.error:
            raise self.error


@pytest.fixture
def ingest_from(session: Session, monkeypatch: pytest.MonkeyPatch):
    def run(*sources: FakeSource) -> Outcome:
        monkeypatch.setattr(ingest, "SOURCES", {source.name: source for source in sources})
        record = Run(action=Action.INGEST, params={})
        session.add(record)
        session.commit()
        return ingest.run(RunContext(session, record), {})

    return run


def test_new_items_create_startups(session: Session, ingest_from) -> None:
    outcome = ingest_from(FakeSource("dir", ACME, GLOBEX))
    assert outcome == Outcome("2 new, 0 changed and 0 unchanged items")
    acme = session.scalars(select(Startup).where(Startup.domain == "acme.com")).one()
    assert [(item.source, item.url) for item in acme.items] == [("dir", ACME.url)]


def test_items_are_updated_only_when_their_content_changes(session: Session, ingest_from) -> None:
    ingest_from(FakeSource("dir", ACME, GLOBEX))
    before = {item.url: item.updated_at for item in session.scalars(select(RawItem))}

    changed = replace(
        ACME, content="Acme sells rockets", company=Company("Acme Space", "acme.space")
    )
    outcome = ingest_from(FakeSource("dir", changed, GLOBEX))

    assert outcome.message == "0 new, 1 changed and 1 unchanged items"
    after = {item.url: item for item in session.scalars(select(RawItem))}
    assert after[ACME.url].content == "Acme sells rockets"
    assert after[ACME.url].updated_at > before[ACME.url]
    assert after[GLOBEX.url].updated_at == before[GLOBEX.url]
    [acme] = after[ACME.url].startups
    assert (acme.name, acme.aliases, acme.domain) == ("Acme Space", ["Acme"], "acme.space")
    assert len(session.scalars(select(Startup)).all()) == 2


def test_items_from_several_sources_feed_one_startup(session: Session, ingest_from) -> None:
    news = ScrapedItem("https://news.test/1", "Acme raises", Company("ACME Inc.", "www.acme.com"))
    ingest_from(FakeSource("dir", ACME), FakeSource("news", news))
    [acme] = session.scalars(select(Startup))
    assert len(acme.items) == 2


def test_a_broken_source_does_not_stop_the_others(session: Session, ingest_from) -> None:
    broken = FakeSource("broken", GLOBEX, error=httpx.ConnectError("no route"))
    with pytest.raises(ActionError, match="Could not scrape Broken: no route"):
        ingest_from(broken, FakeSource("dir", ACME))
    assert [item.url for item in session.scalars(select(RawItem))] == [ACME.url]


def test_switched_off_sources_are_left_out(session: Session, ingest_from) -> None:
    session.add(SourceSetting(name="dir", enabled=False))
    session.commit()
    ingest_from(FakeSource("dir", ACME), FakeSource("other", GLOBEX))
    assert [item.source for item in session.scalars(select(RawItem))] == ["other"]
    assert ingest_from(FakeSource("dir", ACME)).skipped


def test_a_format_change_gives_a_short_error(ingest_from) -> None:
    class Listing(BaseModel):
        batch: str

    with pytest.raises(ValidationError) as invalid:
        TypeAdapter(list[Listing]).validate_python([{"secret": "x" * 100}] * 200)
    with pytest.raises(ActionError) as failure:
        ingest_from(FakeSource("dir", error=invalid.value))
    message = str(failure.value)
    assert "200 invalid values, starting with 0.batch: Field required" in message
    assert len(message) < 200
