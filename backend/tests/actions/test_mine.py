from typing import Any, ClassVar

import pytest
from pydantic import BaseModel, ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from actions import mine
from actions.base import Outcome, RunContext
from db.models import Action, Idea, Market, Run, Startup, now
from errors import RunError
from lenses import LENSES
from lenses.base import Mined, NewIdea, Skipped
from tests.samples import IDEA


class FakeLens:
    name: ClassVar[str] = "fake"
    label: ClassVar[str] = "Fake"
    description: ClassVar[str] = ""

    class Params(BaseModel):
        size: int = 1

    result: Mined | Skipped

    async def run(self, context: RunContext, params: Any, force: bool) -> Mined | Skipped:
        self.received = (params.size, force)
        return self.result


@pytest.fixture
def lens(monkeypatch: pytest.MonkeyPatch) -> FakeLens:
    lens = FakeLens()
    monkeypatch.setitem(LENSES, "fake", lens)
    return lens


@pytest.fixture
def idea(session: Session) -> NewIdea:
    startup = Startup(name="Acme", updated_at=now())
    session.add(startup)
    session.commit()
    return NewIdea(**IDEA, target_market=Market.FRANCE, inspirations=(startup.id,))


def run(session: Session, **params: Any) -> Outcome:
    record = Run(action=Action.MINE, params={})
    session.add(record)
    session.commit()
    return mine.run(RunContext(session, record), {"lens": "fake"} | params)


def test_the_ideas_of_a_lens_are_saved(session: Session, lens: FakeLens, idea: NewIdea) -> None:
    lens.result = Mined([idea])
    assert run(session, params={"size": 2}, force=True) == Outcome("1 idea written")
    assert lens.received == (2, True)
    [saved] = session.scalars(select(Idea))
    assert (saved.lens, saved.title, saved.target_market) == ("fake", IDEA["title"], "france")
    assert [startup.name for startup in saved.inspirations] == ["Acme"]
    assert saved.run.action == Action.MINE


def test_a_lens_can_skip(session: Session, lens: FakeLens) -> None:
    lens.result = Skipped("Nothing new")
    assert run(session) == Outcome("Nothing new", skipped=True)


def test_ideas_found_before_a_failure_are_saved(
    session: Session, lens: FakeLens, idea: NewIdea
) -> None:
    lens.result = Mined([idea], error=RunError("Out of credits"))
    with pytest.raises(RunError, match="Out of credits. 1 idea written"):
        run(session)
    session.rollback()
    assert len(session.scalars(select(Idea)).all()) == 1


def test_a_run_that_misses_an_idea_is_not_complete(
    session: Session, lens: FakeLens, idea: NewIdea
) -> None:
    lens.result = Mined([idea], failures=["Acme: no answer"])
    with pytest.raises(RunError, match="1 idea written, 1 failed"):
        run(session)
    session.rollback()
    assert len(session.scalars(select(Idea)).all()) == 1


def test_a_run_can_find_nothing(session: Session, lens: FakeLens) -> None:
    lens.result = Mined(note="No startup fits this theme")
    assert run(session) == Outcome("0 ideas written. No startup fits this theme")


def test_an_unexpected_error_is_passed_on(session: Session, lens: FakeLens, idea: NewIdea) -> None:
    lens.result = Mined([idea], error=ZeroDivisionError())
    with pytest.raises(ZeroDivisionError):
        run(session)
    session.rollback()
    assert len(session.scalars(select(Idea)).all()) == 1


def test_a_run_without_any_idea_fails(session: Session, lens: FakeLens) -> None:
    lens.result = Mined(failures=["Acme: no answer"])
    with pytest.raises(RunError, match="0 ideas written, 1 failed .first one: Acme: no answer"):
        run(session)


def test_parameters_are_checked_and_completed(lens: FakeLens) -> None:
    assert mine.Params(lens="fake").params == {"size": 1}
    with pytest.raises(ValidationError, match="Unknown lens"):
        mine.Params(lens="unknown")
    with pytest.raises(ValidationError, match="size: Input should be a valid integer"):
        mine.Params(lens="fake", params={"size": "big"})
