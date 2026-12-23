"""Launches a lens twice through the worker, to check what is paid for again."""

from typing import Any

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from db.models import Action, Idea, Run, RunStatus, Startup, now
from tests.fakes import FakeModels
from tests.samples import IDEA
from worker.runner import execute_next_run


@pytest.fixture
def launch(session: Session):
    def launch(lens: str = "geographic_arbitrage", force: bool = False, **params: Any) -> Run:
        run = Run(
            action=Action.MINE,
            params={"lens": lens, "params": params, "force": force},
        )
        session.add(run)
        session.commit()
        execute_next_run()
        session.refresh(run)
        return run

    return launch


@pytest.fixture(autouse=True)
def startups(session: Session) -> None:
    session.add_all(Startup(name=name, updated_at=now()) for name in ("Acme", "Globex"))
    session.commit()


PARAMS = {"target_market": "france", "startups": [1, 2], "theme": ""}


def test_only_the_missing_ideas_are_written_again(launch, models: FakeModels) -> None:
    models.cost = 0.1
    models.answer = lambda prompt: {} if "Acme" in prompt else IDEA
    assert launch(**PARAMS).status == RunStatus.FAILED

    models.prompts.clear()
    models.answer = lambda prompt: IDEA
    assert launch(**PARAMS).status == RunStatus.SUCCEEDED
    [prompt] = models.prompts
    assert "Acme" in prompt

    assert launch(**PARAMS).status == RunStatus.SKIPPED


def test_a_theme_that_nothing_fits_is_paid_for_once(launch, models: FakeModels) -> None:
    models.answer = lambda prompt: {"numbers": []}
    params = {"target_market": "france", "startups": [], "theme": "law"}
    first = launch(**params)
    assert first.status == RunStatus.SUCCEEDED
    assert first.message == "0 ideas written. No startup fits this theme"
    assert launch(**params).status == RunStatus.SKIPPED
    assert len(models.prompts) == 1


def test_a_startup_that_gives_several_ideas_gives_the_missing_ones(
    session: Session, launch, models: FakeModels
) -> None:
    def written(run: Run) -> int | None:
        return session.scalar(select(func.count()).where(Idea.run_id == run.id))

    def answer(prompt: str) -> dict:
        if "<startups>" in prompt:
            customers = ["Notaries", "Vets", "Bakers"]
            return {"swaps": [{"number": 1, "customer": customer} for customer in customers]}
        return {} if "New customer: Vets" in prompt else IDEA

    models.answer = answer
    params = {"target_market": "france", "startups": [1], "customer": "", "count": 3}
    first = launch("vertical_swap", **params)
    assert (first.status, written(first)) == (RunStatus.FAILED, 2)

    models.prompts.clear()
    models.answer = lambda prompt: (
        {"swaps": [{"number": 1, "customer": "Vets"}]} if "<startups>" in prompt else IDEA
    )
    second = launch("vertical_swap", **params)
    assert (second.status, written(second)) == (RunStatus.SUCCEEDED, 1)
    assert "Number of pairs to choose: 1\n" in models.prompts[0]
    assert "Earlier ideas" in models.prompts[0]

    assert launch("vertical_swap", **params).status == RunStatus.SKIPPED
    # The startup is now used, whatever the number of ideas.
    assert launch("vertical_swap", **params | {"count": 1}).message == (
        "These startups have already inspired ideas for this market"
    )


def test_a_startup_that_got_no_idea_comes_first(
    session: Session, launch, models: FakeModels
) -> None:
    def choose(*numbers: int) -> dict:
        return {"swaps": [{"number": number, "customer": "Vets"} for number in numbers]}

    models.cost = 0.1
    models.answer = lambda prompt: (
        choose(1, 2) if "<startups>" in prompt else {} if "Globex" in prompt else IDEA
    )
    params = {"target_market": "france", "startups": [1, 2], "customer": ""}
    assert launch("vertical_swap", **params).status == RunStatus.FAILED
    assert "a new customer: 1, 2\n" in models.prompts[0]

    models.prompts.clear()
    models.answer = lambda prompt: choose(2) if "<startups>" in prompt else IDEA
    assert launch("vertical_swap", **params).status == RunStatus.SUCCEEDED
    assert "Number of pairs to choose: 1\n" in models.prompts[0]
    assert "a new customer: 2\n" in models.prompts[0]

    # The failure is over, so the startups that have not changed since are used.
    session.get_one(Startup, 2).updated_at = now()
    session.commit()
    models.answer = lambda prompt: choose(1) if "<startups>" in prompt else IDEA
    third = launch("vertical_swap", **params)
    assert third.message == "1 idea written. Left out: Acme (already used)"


def test_forcing_a_failed_run_asks_for_every_idea(launch, models: FakeModels) -> None:
    models.cost = 0.1
    models.answer = lambda prompt: (
        {"swaps": [{"number": 1, "customer": customer} for customer in ("Vets", "Bakers")]}
        if "<startups>" in prompt
        else {}
        if "New customer: Vets" in prompt
        else IDEA
    )
    params = {"target_market": "france", "startups": [1], "customer": "", "count": 2}
    assert launch("vertical_swap", **params).status == RunStatus.FAILED
    models.prompts.clear()
    launch("vertical_swap", force=True, **params)
    assert "Number of pairs to choose: 2\n" in models.prompts[0]


def test_a_failed_run_with_nothing_left_to_write_is_not_paid_for(
    launch, models: FakeModels
) -> None:
    models.cost = 0.1

    models.answer = lambda prompt: (
        {"swaps": [{"number": number, "customer": "Vets"} for number in (1, 2)]}
        if "<startups>" in prompt
        else {}
        if "Globex" in prompt
        else IDEA
    )
    params = {"target_market": "france", "startups": [1, 2], "customer": ""}
    assert launch("vertical_swap", **params).status == RunStatus.FAILED
    models.answer = lambda prompt: (
        {"swaps": [{"number": 1, "customer": "Vets"}]} if "<startups>" in prompt else IDEA
    )
    assert launch("vertical_swap", **params | {"startups": [2]}).status == RunStatus.SUCCEEDED

    models.prompts.clear()
    last = launch("vertical_swap", **params)
    assert (last.status, models.prompts) == (RunStatus.SKIPPED, [])
    assert last.message == (
        "These startups have already inspired ideas for this market. "
        "Left out: Globex (already used)"
    )
