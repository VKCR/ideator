import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

import lenses.trend_cluster
from db.models import Idea, Market, RunStatus
from tests.fakes import FakeModels
from tests.samples import IDEA

TREND = {key: IDEA[key] for key in ("title", "pitch", "what_changed", "enabler")}


@pytest.fixture(autouse=True)
def trends(models: FakeModels) -> list[list[int]]:
    """The numbers of the startups in each trend that the model finds."""
    trends = [[1, 2, 3]]
    models.cost = 0.01
    models.answer = lambda prompt: (
        {
            "trends": [
                {"name": f"Trend {n}", "shared": "They sell", "numbers": numbers}
                for n, numbers in enumerate(trends, 1)
            ]
        }
        if "<startups>" in prompt
        else TREND
    )
    return trends


@pytest.fixture(autouse=True)
def startups(add) -> None:
    for name in ("Acme", "Globex", "Initech", "Umbrella"):
        add(name)


def test_each_trend_gives_an_idea(launch, saved, trends, models: FakeModels) -> None:
    # A startup can be in several trends. Unknown and repeated numbers don't count.
    trends[:] = [[1, 2, 3], [2, 3, 4, 4, 9], [1, 1, 2, 8]]
    run = launch("trend_cluster")
    assert run.message == "2 ideas written"
    assert saved(run) == [["Acme", "Globex", "Initech"], ["Globex", "Initech", "Umbrella"]]
    assert "Number of trends to find: 10\n" in models.prompts[0]
    assert "Target market" not in "".join(models.prompts)


def test_a_trend_has_placeholders_instead_of_a_company(session: Session, launch) -> None:
    launch("trend_cluster")
    [idea] = session.scalars(select(Idea))
    assert (idea.title, idea.target_market) == (IDEA["title"], Market.WORLD)
    assert {idea.problem, idea.customer, idea.business_model, idea.distribution} == {
        "Not applicable"
    }


def test_a_large_trend_is_described_from_some_of_its_startups(
    launch, saved, models: FakeModels, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(lenses.trend_cluster, "MAX_PROFILES", 2)
    assert saved(launch("trend_cluster")) == [["Acme", "Globex", "Initech"]]
    assert models.prompts[1].count("<startup ") == 2


def test_a_trend_has_a_maximum_size(launch, saved, trends, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(lenses.trend_cluster, "MAX_MEMBERS", 3)
    trends[:] = [[4, 1, 2, 3]]
    assert saved(launch("trend_cluster")) == [["Acme", "Globex", "Umbrella"]]


def test_no_more_trends_than_asked(launch, saved, trends) -> None:
    trends[:] = [[1, 2, 3], [2, 3, 4]]
    assert saved(launch("trend_cluster", count=1)) == [["Acme", "Globex", "Initech"]]


def test_the_model_is_told_the_earlier_trends(launch, models: FakeModels) -> None:
    launch("trend_cluster")
    models.prompts.clear()
    assert launch("trend_cluster").status == RunStatus.SKIPPED
    assert launch("trend_cluster", force=True).status == RunStatus.SUCCEEDED
    known = f"Earlier ideas, not to repeat:\n- {IDEA['title']} (Acme, Globex, Initech)"
    assert known in models.prompts[0]


def test_a_trend_takes_several_startups(launch) -> None:
    run = launch("trend_cluster", startups=[1, 2, 99])
    assert run.status == RunStatus.FAILED
    assert run.error == "A trend takes 3 startups. Left out: #99 (unknown)"


def test_no_trend_is_found(launch, trends) -> None:
    trends.clear()
    assert launch("trend_cluster").message == "0 ideas written. No trend was found"
    trends[:] = [[1, 2]]
    run = launch("trend_cluster", count=1)
    assert run.status == RunStatus.FAILED
    assert "none had enough startups" in run.error
