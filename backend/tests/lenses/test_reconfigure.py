from typing import Any

import pytest

import lenses.reconfigure
from db.models import RunStatus
from tests.fakes import FakeModels
from tests.samples import IDEA


def combine(*numbers: int) -> dict[str, Any]:
    pieces = [{"number": number, "piece": f"Piece of {number}"} for number in numbers]
    return {"concept": f"Mix of {numbers}", "pieces": pieces, "reason": "No handover"}


@pytest.fixture(autouse=True)
def combinations(models: FakeModels) -> list[dict[str, Any]]:
    """What the model finds."""
    combinations = [combine(1, 2)]
    models.cost = 0.01
    models.answer = lambda prompt: (
        {"combinations": combinations} if "<startups>" in prompt else IDEA
    )
    return combinations


def test_pieces_of_startups_are_recombined(
    add, launch, saved, combinations, models: FakeModels, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(lenses.reconfigure, "MAX_CHARACTERS", 40)
    add("Acme", "Short", "Invoices and stock")
    add("Globex", "Rotas and payroll and much more")
    add("Initech")
    # Two pieces can come from one startup, and one that is unknown spoils the idea.
    combinations[:] = [combine(1, 2, 1), combine(3), combine(2, 9)]
    assert saved(launch("reconfigure")) == [["Acme", "Globex"], ["Initech"]]
    search, *writing = models.prompts
    assert "Number of ideas to find: 10\n" in search
    [mix] = [prompt for prompt in writing if "Acme" in prompt]
    assert "- Acme: Piece of 1\n- Globex: Piece of 2\n- Acme: Piece of 1\n" in mix
    # The pages of each startup get an equal share.
    assert "<pages>\nInvoices and stock\n\n\n</pages>" in mix
    assert "<pages>\nRotas and payroll an\n</pages>" in mix


def test_a_small_group_is_compared_in_detail(
    add, launch, models: FakeModels, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(lenses.reconfigure, "MAX_PROFILES", 2)
    add("Acme", problem="Anvils are rare")
    add("Globex")
    launch("reconfigure")
    assert "Problem: Anvils are rare" in models.prompts[0]

    add("Initech")
    models.prompts.clear()
    launch("reconfigure")
    assert "Problem: Anvils are rare" not in models.prompts[0]


def test_nothing_smarter_is_found(add, launch, combinations) -> None:
    add("Acme")
    combinations.clear()
    message = "0 ideas written. No smarter combination was found"
    assert launch("reconfigure").message == message
    combinations[:] = [combine(5)]
    run = launch("reconfigure", count=1)
    assert run.status == RunStatus.FAILED
    assert "chose none from the list" in run.error
