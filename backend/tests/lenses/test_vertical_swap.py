from typing import Any

import pytest

from db.models import RunStatus
from tests.fakes import FakeModels
from tests.samples import IDEA


def vertical(number: int, customer: str, rating: int = 3) -> dict[str, Any]:
    ratings = {"pain": rating, "budget": rating, "reach": rating}
    return {"number": number, "customer": customer, "reason": f"{customer} use paper", **ratings}


@pytest.fixture(autouse=True)
def verticals(models: FakeModels) -> list[dict[str, Any]]:
    """What the model lists."""
    verticals = [vertical(1, "Notaries")]
    models.cost = 0.01
    models.answer = lambda prompt: {"verticals": verticals} if "<startups>" in prompt else IDEA
    return verticals


def test_the_best_verticals_are_kept(add, launch, saved, verticals, models: FakeModels) -> None:
    add("Acme", hq_country="FR")
    add("Globex")
    verticals[:] = [
        vertical(1, "Bakers", 2),
        vertical(1, "Notaries", 5),
        vertical(9, "Unknown", 5),
        vertical(1, "notaries", 5),
        vertical(2, "Vets", 4),
        vertical(2, "Florists", 1),
    ]
    # A startup that is already in the market can serve other verticals there.
    assert saved(launch("vertical_swap", count=2)) == [["Acme"], ["Globex"]]
    comparison, *writing = models.prompts
    assert "Number of verticals to list: 12\n" in comparison
    [acme] = [prompt for prompt in writing if "Acme" in prompt]
    assert "New vertical: Notaries\nWhy it was chosen: Notaries use paper\n" in acme
    # The writer knows what it was preferred to, for the same startup.
    assert "- Bakers: Bakers use paper" in acme
    assert "Florists" not in acme


def test_one_startup_can_give_several_ideas(add, launch, saved, verticals, models) -> None:
    acme = add("Acme")
    add("Globex")
    verticals[:] = [vertical(1, name) for name in ("Notaries", "Vets", "Bakers")]
    run = launch("vertical_swap", startups=[acme.id], target_market="world")
    assert saved(run) == [["Acme"]] * 3
    assert "Globex" not in models.prompts[0]
    assert models.prompts[0].startswith("Target market: the world\nNumber of verticals to list: 20")


def test_equally_good_verticals_come_from_different_startups(add, launch, saved, verticals) -> None:
    add("Acme")
    add("Globex")
    verticals[:] = [vertical(1, "Notaries"), vertical(1, "Vets"), vertical(2, "Bakers")]
    assert saved(launch("vertical_swap", count=2)) == [["Acme"], ["Globex"]]


def test_nothing_fits(add, launch, verticals) -> None:
    add("Acme")
    verticals.clear()
    assert launch("vertical_swap").message == "0 ideas written. No other vertical fits"


def test_a_choice_outside_the_list_is_an_error(add, launch, verticals) -> None:
    add("Acme")
    verticals[:] = [vertical(7, "Notaries")]
    run = launch("vertical_swap")
    assert run.status == RunStatus.FAILED
    assert "chose none from the list" in run.error


def test_the_ideas_written_before_the_cap_are_kept(
    add, launch, saved, verticals, models: FakeModels
) -> None:
    add("Acme")
    verticals[:] = [vertical(1, f"Trade {n}") for n in range(20)]
    models.cost = 1
    run = launch("vertical_swap", count=20)
    assert run.status == RunStatus.FAILED
    assert 0 < len(saved(run)) < 20
    assert "spending cap" in run.error
