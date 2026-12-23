from collections.abc import Callable
from typing import Any

import pytest
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from actions import assess
from actions.base import Outcome, RunContext
from db.models import Action, Assessment, Idea, Market, Run, Startup
from errors import RunError
from tests.fakes import FakeModels
from tests.samples import IDEA, REPORT

PAGES = [
    {"url": "https://rival.test/", "title": "Rival", "content": "Rival rents anvils"},
    {"url": "https://law.test/", "title": "Law", "content": "Anvils are regulated"},
    {"url": "https://unused.test/", "title": "Unused", "content": "Nothing useful"},
]


@pytest.fixture
def idea(session: Session) -> Idea:
    idea = Idea(
        **IDEA,
        target_market=Market.FRANCE,
        lens="fake",
        run=Run(action=Action.MINE, params={}),
        inspirations=[Startup(name="Acme", one_liner="Sells anvils")],
    )
    session.add(idea)
    session.commit()
    return idea


@pytest.fixture
def run(session: Session, idea: Idea) -> Callable[..., Outcome]:
    def run(**params: Any) -> Outcome:
        record = Run(action=Action.ASSESS, params={})
        session.add(record)
        session.commit()
        return assess.run(
            RunContext(session, record), {"idea": idea.id, "target_market": "france"} | params
        )

    return run


@pytest.fixture(autouse=True)
def research(models: FakeModels) -> None:
    models.notes = "Rival is a competitor"
    models.pages = PAGES
    models.answer = lambda prompt: REPORT
    models.cost = 0.1


def test_the_report_is_saved_with_the_pages_it_cites(
    session: Session, idea: Idea, run, models: FakeModels
) -> None:
    assert run() == Outcome(f"{idea.title}: uncertain, with medium confidence")
    [saved] = session.scalars(select(Assessment))
    assert (saved.idea, saved.target_market) == (idea, Market.FRANCE)
    assert (saved.verdict, saved.confidence, saved.competition) == ("uncertain", "medium", "weak")
    assert saved.report["rationale"] == REPORT["rationale"]
    assert saved.report["sources"] == [
        {"number": 1, "title": "Rival", "url": "https://rival.test/"},
        {"number": 2, "title": "Law", "url": "https://law.test/"},
    ]


def test_the_report_is_written_from_the_idea_the_notes_and_the_pages(
    run, models: FakeModels
) -> None:
    run()
    research, report = models.prompts
    assert "Target market: France" in research
    assert IDEA["problem"] in research
    assert "Acme: Sells anvils" in research
    assert "Rival is a competitor" in report
    assert '<page number="2" url="https://law.test/">\nLaw\nAnvils are regulated' in report


def test_a_page_that_was_not_found_can_not_be_cited(run, models: FakeModels) -> None:
    invented = REPORT | {"blockers": [{"text": "Anvils are banned", "pages": [9]}]}
    answers = iter([invented, REPORT])
    models.answer = lambda prompt: next(answers)
    run()
    assert len(models.prompts) == 3

    models.answer = lambda prompt: invented
    with pytest.raises(RunError, match="Could not assess the idea"):
        run()


@pytest.mark.parametrize("field", ["blockers", "enablers"])
def test_facts_need_a_page(run, models: FakeModels, field: str) -> None:
    models.answer = lambda prompt: REPORT | {field: [{"text": "So I believe", "pages": []}]}
    with pytest.raises(RunError):
        run()


def test_competitors_need_a_page(run, models: FakeModels) -> None:
    [company] = REPORT["competition"]["companies"]
    competition = REPORT["competition"] | {"companies": [company | {"pages": []}]}
    models.answer = lambda prompt: REPORT | {"competition": competition}
    with pytest.raises(RunError):
        run()


def test_the_competition_rating_needs_companies(run, models: FakeModels) -> None:
    competition = REPORT["competition"] | {"companies": []}
    models.answer = lambda prompt: REPORT | {"competition": competition}
    with pytest.raises(RunError):
        run()
    models.answer = lambda prompt: REPORT | {"competition": competition | {"rating": "none"}}
    run()


def test_a_page_is_cited_once_by_a_statement(session: Session, run, models: FakeModels) -> None:
    models.answer = lambda prompt: REPORT | {"blockers": [{"text": "A law", "pages": [2, 2]}]}
    run()
    [saved] = session.scalars(select(Assessment))
    assert saved.report["blockers"][0]["pages"] == [2]


def test_another_market_can_be_assessed(session: Session, run, models: FakeModels) -> None:
    run()
    run(target_market="world")
    markets = session.scalars(select(Assessment.target_market).order_by(Assessment.id)).all()
    assert markets == [Market.FRANCE, Market.WORLD]
    # What was adapted to France is left out for another market.
    assert IDEA["what_changed"] in models.prompts[0]
    assert IDEA["what_changed"] not in models.prompts[2]


def test_a_research_without_pages_fails(session: Session, run, models: FakeModels) -> None:
    models.pages = []
    with pytest.raises(RunError, match="found no page"):
        run()
    assert not session.scalars(select(Assessment)).all()


def test_an_unknown_idea(run) -> None:
    with pytest.raises(RunError, match="no idea #99"):
        run(idea=99)


@pytest.mark.parametrize("values", [{}, {"idea": 1}, {"idea": 1, "target_market": "mars"}])
def test_invalid_parameters(values: dict) -> None:
    with pytest.raises(ValidationError):
        assess.Params.model_validate(values)
