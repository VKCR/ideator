"""Launches a lens twice, to check what is paid for again."""

from datetime import timedelta

import pytest
from sqlalchemy.orm import Session

from db.models import RunStatus, Startup, now
from tests.fakes import FakeModels
from tests.samples import IDEA


@pytest.fixture(autouse=True)
def startups(add, models: FakeModels) -> None:
    models.cost = 0.1
    add("Acme")
    add("Globex")


def answer(*customers: str, failing: str = ""):
    """Lists verticals for the first startup, and fails to write about one of them."""
    verticals = [
        {"number": 1, "customer": one, "reason": "Paper", "pain": 3, "budget": 3, "reach": 3}
        for one in customers
    ]
    return lambda prompt: (
        {"verticals": verticals}
        if "<startups>" in prompt
        else {}
        if failing and f"New vertical: {failing}" in prompt
        else IDEA
    )


def test_only_the_missing_ideas_are_written_again(launch, models: FakeModels) -> None:
    models.answer = lambda prompt: {} if "Acme" in prompt else IDEA
    assert launch("geographic_arbitrage", startups=[1, 2]).status == RunStatus.FAILED

    models.prompts.clear()
    models.answer = lambda prompt: IDEA
    assert launch("geographic_arbitrage", startups=[1, 2]).status == RunStatus.SUCCEEDED
    [prompt] = models.prompts
    assert "Acme" in prompt
    assert launch("geographic_arbitrage", startups=[1, 2]).status == RunStatus.SKIPPED


def test_a_theme_that_nothing_fits_is_paid_for_once(launch, models: FakeModels) -> None:
    models.answer = lambda prompt: {"numbers": []}
    first = launch("geographic_arbitrage", theme="law")
    assert first.status == RunStatus.SUCCEEDED
    assert first.message == "0 ideas written. No startup fits"
    assert launch("geographic_arbitrage", theme="law").status == RunStatus.SKIPPED
    assert len(models.prompts) == 1


def test_a_failed_run_asks_for_the_missing_number(launch, saved, models: FakeModels) -> None:
    models.answer = answer("Notaries", "Vets", "Bakers", failing="Vets")
    first = launch("vertical_swap", count=3)
    assert (first.status, len(saved(first))) == (RunStatus.FAILED, 2)

    models.prompts.clear()
    models.answer = answer("Vets", "Florists")
    second = launch("vertical_swap", count=3)
    assert (second.status, len(saved(second))) == (RunStatus.SUCCEEDED, 1)
    assert "Earlier ideas, not to repeat:" in models.prompts[0]
    assert launch("vertical_swap", count=3).status == RunStatus.SKIPPED
    # Other parameters are another run, which can use the same startups.
    assert launch("vertical_swap", count=2).status == RunStatus.SUCCEEDED


def test_an_idea_counts_until_its_startup_changes(
    session: Session, launch, saved, models: FakeModels
) -> None:
    models.answer = answer("Notaries", "Vets", failing="Vets")
    launch("vertical_swap", count=2)
    session.get_one(Startup, 1).updated_at = now() + timedelta(seconds=1)
    session.commit()
    models.answer = answer("Notaries", "Vets")
    assert len(saved(launch("vertical_swap", count=2))) == 2


def test_forcing_a_failed_run_asks_for_every_idea(launch, saved, models: FakeModels) -> None:
    models.answer = answer("Notaries", "Vets", failing="Vets")
    assert launch("vertical_swap", count=2).status == RunStatus.FAILED
    # It fails again, but by now there are as many ideas as were asked for.
    assert len(saved(launch("vertical_swap", count=2, force=True))) == 1
    models.prompts.clear()
    last = launch("vertical_swap", count=2)
    assert (last.status, models.prompts) == (RunStatus.SKIPPED, [])
    assert last.message == "The ideas asked for have already been written"
