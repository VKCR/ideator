import asyncio
from collections.abc import Callable
from typing import Any

import pytest
from sqlalchemy.orm import Session

from actions.base import RunContext
from db.models import Action, Idea, Market, Run, RunStatus, Startup, now
from errors import RunError
from lenses.base import Mined, Skipped, dump_params
from lenses.vertical_swap import Params, VerticalSwap
from tests.fakes import FakeModels
from tests.samples import IDEA

LENS = VerticalSwap()


@pytest.fixture
def add(session: Session) -> Callable[..., Startup]:
    def add(name: str, **values: Any) -> Startup:
        startup = Startup(name=name, one_liner=f"{name} sells", **({"updated_at": now()} | values))
        session.add(startup)
        session.commit()
        return startup

    return add


@pytest.fixture
def mine(session: Session) -> Callable[..., Mined | Skipped]:
    """Runs the lens and saves what it finds, as the Mine action does."""

    def mine(force: bool = False, **values: Any) -> Mined | Skipped:
        params = Params.model_validate(values)
        run = Run(
            action=Action.MINE,
            params={"lens": LENS.name, "params": dump_params(params), "force": force},
            started_at=now(),
        )
        session.add(run)
        session.commit()
        result = asyncio.run(LENS.run(RunContext(session, run), params, force))
        run.status = RunStatus.SKIPPED if isinstance(result, Skipped) else RunStatus.SUCCEEDED
        if isinstance(result, Mined):
            for idea in result.ideas:
                inspirations = [session.get_one(Startup, id) for id in idea.inspirations]
                values = vars(idea) | {"inspirations": inspirations}
                session.add(Idea(run=run, lens=LENS.name, **values))
        session.commit()
        return result

    return mine


@pytest.fixture(autouse=True)
def swaps(models: FakeModels) -> list[tuple[int, str]]:
    """The pairs that the model chooses."""
    swaps = [(1, "Notaries")]
    models.cost = 0.01
    models.answer = lambda prompt: (
        {"swaps": [{"number": number, "customer": customer} for number, customer in swaps]}
        if "<startups>" in prompt
        else IDEA
    )
    return swaps


def inspirations(result: Mined | Skipped) -> list[int]:
    assert isinstance(result, Mined)
    return [id for idea in result.ideas for id in idea.inspirations]


def test_each_pair_gives_an_idea(add, mine, swaps, models: FakeModels) -> None:
    acme, globex = add("Acme", hq_country="FR"), add("Globex")
    swaps[:] = [(2, "Notaries"), (9, "Vets"), (1, "Bakers"), (2, "notaries"), (2, "Vets")]
    result = mine()
    # A startup that is already in the market can serve other customers there.
    assert sorted(inspirations(result)) == [acme.id, globex.id, globex.id]
    assert isinstance(result, Mined)
    assert result.ideas[0].target_market == Market.FRANCE
    written = [prompt for prompt in models.prompts if "<startups>" not in prompt]
    assert ["New customer: " in prompt for prompt in written] == [True] * 3
    assert any("Bakers" in prompt and "Acme" in prompt for prompt in written)


def test_several_ideas_can_come_from_one_startup(add, mine, swaps, models: FakeModels) -> None:
    acme = add("Acme")
    add("Globex")
    swaps[:] = [(1, "Notaries"), (1, "Vets"), (1, "Bakers")]
    assert inspirations(mine(startups=[acme.id], count=2)) == [acme.id] * 2
    assert "Number of pairs to choose: 2" in models.prompts[0]
    assert "Globex" not in models.prompts[0]


def test_only_the_startups_that_can_be_used_are_counted(
    add, mine, swaps, models: FakeModels
) -> None:
    acme, globex, closed = add("Acme"), add("Globex"), add("Initech", active=False)
    mine(startups=[acme.id])
    swaps[:] = [(1, "Notaries"), (1, "Vets"), (1, "Bakers")]
    models.prompts.clear()
    result = mine(startups=[acme.id, globex.id, closed.id])
    assert inspirations(result) == [globex.id]
    assert "Number of pairs to choose: 1\n" in models.prompts[0]


def test_the_customer_and_the_world_are_passed_on(add, mine, models: FakeModels) -> None:
    add("Acme")
    mine(customer=" notaries ", target_market="world")
    assert models.prompts[0].startswith("Target market: the world\nNew customer: notaries\n")


def test_a_startup_is_used_once_for_each_customer(add, mine, models: FakeModels) -> None:
    acme, globex = add("Acme"), add("Globex")
    assert inspirations(mine()) == [acme.id]
    # The parameters are the same, and nothing has changed.
    assert mine() == Skipped("No startup has changed since the last run with these parameters")
    assert inspirations(mine(count=1)) == [globex.id]
    assert mine(count=2) == Skipped("These startups have already inspired ideas for this market")

    assert inspirations(mine(customer="Vets")) == [acme.id]
    assert mine(customer="vets", startups=[acme.id]) == Skipped(
        "These startups have already inspired ideas for this market and this customer"
    )
    assert inspirations(mine(target_market="eu")) == [acme.id]

    models.prompts.clear()
    assert inspirations(mine(force=True)) == [acme.id]
    choice, writing = models.prompts
    assert f"- 1: {IDEA['title']}" in choice
    assert "clearly different" in writing


def test_a_customer_that_no_startup_fits(add, mine, swaps) -> None:
    add("Acme")
    swaps.clear()
    result = mine(customer="Astronauts")
    assert isinstance(result, Mined)
    assert (result.ideas, result.note) == ([], "No startup fits this customer")


def test_a_choice_outside_the_list_is_an_error(add, mine, swaps) -> None:
    add("Acme")
    swaps[:] = [(7, "Notaries")]
    with pytest.raises(RunError, match="chose none from the list"):
        mine()


def test_the_ideas_written_before_the_cap_are_kept(add, mine, swaps, models: FakeModels) -> None:
    add("Acme")
    swaps[:] = [(1, f"Trade {n}") for n in range(10)]
    models.cost = 0.7
    result = mine(count=10)
    assert isinstance(result, Mined)
    assert 0 < len(result.ideas) < 10
    assert "spending cap" in str(result.error)
