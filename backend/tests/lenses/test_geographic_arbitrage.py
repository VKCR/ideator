import asyncio
from collections.abc import Callable
from datetime import timedelta
from typing import Any

import pytest
from pydantic import ValidationError
from sqlalchemy.orm import Session

from actions.base import RunContext
from db.models import Action, FundingStage, Idea, Market, RevenueStage, Run, RunStatus, Startup, now
from errors import RunError
from lenses.base import Mined, Skipped, dump_params
from lenses.geographic_arbitrage import GeographicArbitrage, Params
from tests.fakes import FakeModels
from tests.samples import IDEA

LENS = GeographicArbitrage()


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
    def mine(force: bool = False, **values: Any) -> Mined | Skipped:
        run = Run(action=Action.MINE, params={}, started_at=now())
        session.add(run)
        session.commit()
        return asyncio.run(LENS.run(RunContext(session, run), Params.model_validate(values), force))

    return mine


@pytest.fixture(autouse=True)
def choices(models: FakeModels) -> list[int]:
    """The numbers of the startups that the model chooses."""
    numbers = [1]
    models.answer = lambda prompt: {"numbers": numbers} if "<startups>" in prompt else IDEA
    return numbers


def inspirations(result: Mined | Skipped) -> list[int]:
    assert isinstance(result, Mined)
    return [id for idea in result.ideas for id in idea.inspirations]


def save(session: Session, startup: Startup, **values: Any) -> Idea:
    """An idea that an earlier run drew from the startup."""
    run = Run(action=Action.MINE, params={}, started_at=now())
    idea = Idea(
        **(IDEA | {"target_market": Market.FRANCE} | values),
        lens=LENS.name,
        run=run,
        inspirations=[startup],
    )
    session.add(idea)
    session.commit()
    return idea


def test_ideas_come_from_the_startups_chosen_by_the_model(
    add, mine, choices: list[int], models: FakeModels
) -> None:
    startups = [add(f"Startup {n}") for n in range(3)]
    # Unknown and repeated numbers are ignored.
    choices[:] = [3, 99, 1, 3, 0, -1]
    result = mine()
    assert sorted(inspirations(result)) == [startups[0].id, startups[2].id]
    assert result.ideas[0].title == IDEA["title"]
    assert result.ideas[0].target_market == Market.FRANCE
    assert len(models.prompts) == 3


def test_no_more_ideas_than_asked(add, mine, choices: list[int]) -> None:
    for n in range(4):
        add(f"Startup {n}")
    choices[:] = [4, 3, 2, 1]
    assert len(inspirations(mine(count=2))) == 2


@pytest.mark.parametrize(
    ("place", "france", "eu"),
    [
        ({"hq_country": "US", "markets_served": ["US", "CA"]}, True, True),
        ({"hq_country": None}, True, True),
        ({"hq_country": "GB"}, True, True),
        ({"hq_country": "DE"}, True, False),
        ({"hq_country": "US", "markets_served": ["ES"]}, True, False),
        ({"hq_country": "FR"}, False, False),
        ({"hq_country": "US", "markets_served": ["US", "FR"]}, False, False),
        ({"hq_country": "US", "markets_served": ["EU"]}, False, False),
        ({"hq_country": "US", "markets_served": ["WORLD"]}, False, False),
        ({"hq_country": "US", "active": False}, False, False),
        ({"hq_country": "US", "updated_at": None}, False, False),
    ],
)
def test_only_startups_absent_from_the_market_are_considered(
    add, mine, place: dict, france: bool, eu: bool
) -> None:
    startup = add("Acme", **place)
    for market, expected in ((Market.FRANCE, france), (Market.EU, eu)):
        if expected:
            assert inspirations(mine(target_market=market)) == [startup.id]
        else:
            with pytest.raises(RunError, match="no startup to draw ideas from"):
                mine(target_market=market)


def test_the_user_can_choose_the_startups(add, mine, models: FakeModels) -> None:
    acme, _, initech, french = add("Acme"), add("Globex"), add("Initech"), add("X", hq_country="FR")
    chosen = [initech.id, acme.id, french.id]
    assert sorted(inspirations(mine(startups=chosen))) == [acme.id, initech.id]
    # There is nothing left to choose, so no call is spent on it.
    assert len(models.prompts) == 2
    with pytest.raises(RunError, match=r"None of these startups can be used: X .already in France"):
        mine(startups=[french.id])


def test_the_user_is_told_which_startups_were_left_out(session: Session, add, mine) -> None:
    acme, used = add("Acme"), add("Globex")
    closed, french = add("Initech", active=False), add("X", hq_country="FR")
    save(session, used)
    result = mine(startups=[acme.id, used.id, closed.id, french.id, 99])
    assert inspirations(result) == [acme.id]
    assert result.note == (
        "Left out: #99 (unknown), Initech (closed), X (already in France), Globex (already used)"
    )


def test_a_skipped_run_also_explains_what_was_left_out(session: Session, add, mine) -> None:
    acme, closed = add("Acme"), add("Initech", active=False)
    save(session, acme)
    assert mine(startups=[acme.id, closed.id]) == Skipped(
        "These startups have already inspired ideas for this market. Left out: Initech (closed)"
    )


def test_only_the_startups_the_user_chose_are_explained(add, mine) -> None:
    add("Acme")
    add("Initech", active=False)
    add("X", hq_country="FR")
    assert mine().note == ""


def test_a_theme_that_only_fits_a_startup_already_used(
    session: Session, add, mine, choices: list[int]
) -> None:
    acme, globex = add("Acme"), add("Globex")
    save(session, acme)
    choices.clear()
    assert mine(theme="law").note == "No startup fits"
    # Two startups for one idea leave a choice to make.
    initech = add("Initech")
    assert mine(startups=[acme.id, globex.id, initech.id], count=1).note == (
        "No startup fits. Left out: Acme (already used)"
    )


def test_a_choice_outside_the_list_is_an_error(add, mine, choices: list[int]) -> None:
    add("Acme")
    choices[:] = [77]
    with pytest.raises(RunError, match="chose none from the list"):
        mine()


def test_an_unexpected_error_keeps_the_ideas_already_written(add, mine, models: FakeModels) -> None:
    ids = [add(name).id for name in ("Acme", "Globex")]

    def answer(prompt: str) -> dict:
        if "Globex" in prompt:
            raise ZeroDivisionError
        return IDEA

    models.answer = answer
    result = mine(startups=ids)
    assert inspirations(result) == [ids[0]]
    assert isinstance(result.error, ZeroDivisionError)


def test_the_model_gets_the_theme_and_the_traction(
    add, mine, choices: list[int], models: FakeModels
) -> None:
    add("Acme")
    add("Globex", revenue_stage=RevenueStage.POST_REVENUE, funding_stage=FundingStage.SERIES_A)
    choices.clear()
    assert mine(theme=" law ") == Mined(note="No startup fits")
    [prompt] = models.prompts
    assert "Theme: law\n" in prompt
    assert prompt.index("1. Globex | post-revenue | series a") < prompt.index("2. Acme")


def test_a_pre_seed_round_is_not_traction(
    add, mine, choices: list[int], models: FakeModels
) -> None:
    add("Unknown")
    add("Early", funding_stage=FundingStage.PRE_SEED)
    add("Funded", funding_stage=FundingStage.SEED)
    choices.clear()
    mine()
    [prompt] = models.prompts
    assert prompt.index("1. Funded") < prompt.index("2. Unknown") < prompt.index("3. Early")


def test_nothing_is_repeated_until_a_startup_changes(
    session: Session, add, mine, models: FakeModels
) -> None:
    acme = add("Acme")
    params = Params.model_validate({"startups": [acme.id]})
    earlier = Run(
        action=Action.MINE,
        params={"lens": LENS.name, "params": dump_params(params), "force": False},
        status=RunStatus.SUCCEEDED,
        started_at=now(),
    )
    session.add(earlier)
    session.commit()
    assert isinstance(mine(startups=[acme.id]), Skipped)
    assert not models.prompts
    # Other parameters are another run.
    assert isinstance(mine(startups=[acme.id], count=1), Mined)
    assert isinstance(mine(startups=[acme.id], force=True), Mined)

    acme.updated_at = now() + timedelta(seconds=1)
    session.commit()
    assert isinstance(mine(startups=[acme.id]), Mined)


@pytest.mark.parametrize("status", [RunStatus.FAILED, RunStatus.SKIPPED])
def test_only_a_successful_run_counts(session: Session, add, mine, status: RunStatus) -> None:
    add("Acme")
    params = {"lens": LENS.name, "params": dump_params(Params()), "force": False}
    session.add(Run(action=Action.MINE, params=params, status=status, started_at=now()))
    session.commit()
    assert isinstance(mine(), Mined)


def test_startups_already_used_for_the_market_are_left_out(
    session: Session, add, mine, models: FakeModels
) -> None:
    acme, globex = add("Acme"), add("Globex")
    save(session, acme)
    assert inspirations(mine()) == [globex.id]
    save(session, globex)
    assert mine() == Skipped("These startups have already inspired ideas for this market")
    assert inspirations(mine(target_market="eu")) == [acme.id]

    # The model is told what to avoid.
    models.prompts.clear()
    assert inspirations(mine(force=True)) == [acme.id]
    assert "clearly different" in models.prompts[-1]
    assert IDEA["pitch"] in models.prompts[-1]

    globex.updated_at = now() + timedelta(seconds=1)
    session.commit()
    assert inspirations(mine()) == [globex.id]


def test_a_failed_idea_does_not_lose_the_others(add, mine, models: FakeModels) -> None:
    ids = [add(name).id for name in ("Acme", "Globex")]
    models.answer = lambda prompt: {} if "Acme" in prompt else IDEA
    result = mine(startups=ids)
    assert inspirations(result) == [ids[1]]
    [failure] = result.failures
    assert failure.startswith("Acme: ")


def test_reaching_the_cap_keeps_the_ideas_already_paid_for(add, mine, models: FakeModels) -> None:
    ids = [add(f"Startup {n}").id for n in range(10)]
    models.cost = 2
    result = mine(startups=ids)
    assert 0 < len(result.ideas) < 10
    assert "spending cap" in str(result.error)


@pytest.mark.parametrize(
    "values",
    [
        {"target_market": "world"},
        {"count": 0},
        {"count": 51},
        {"startups": [1], "theme": "law"},
        {"unknown": 1},
    ],
)
def test_invalid_parameters(values: dict) -> None:
    with pytest.raises(ValidationError):
        Params.model_validate(values)


def test_the_same_parameters_are_stored_in_the_same_way() -> None:
    one = Params.model_validate({"startups": [2, 1, 2]})
    two = Params.model_validate({"startups": [1, 2], "theme": " ", "target_market": "france"})
    assert dump_params(one) == dump_params(two)
