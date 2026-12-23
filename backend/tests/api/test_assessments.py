import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from db.models import Action, Assessment, Confidence, Idea, Market, Run, Verdict
from tests.samples import IDEA, REPORT


@pytest.fixture(autouse=True)
def assessments(session: Session) -> None:
    run = Run(action=Action.MINE, params={})
    ideas = [
        Idea(**(IDEA | {"title": title}), target_market=Market.FRANCE, lens="fake", run=run)
        for title in ("Anvils", "Billing", "Candles")
    ]
    session.add_all(ideas)
    session.flush()
    other_run = Run(action=Action.ASSESS, params={})
    for idea, market, verdict in (
        (ideas[0], Market.FRANCE, "weak"),
        (ideas[1], Market.EU, "uncertain"),
        (ideas[0], Market.EU, "promising"),
    ):
        report = REPORT | {"verdict": verdict, "sources": []}
        session.add(
            Assessment(
                idea=idea,
                run=other_run if verdict == "uncertain" else run,
                target_market=market,
                verdict=verdict,
                confidence="medium",
                competition="weak",
                report=report,
            )
        )
        session.flush()
    session.commit()


@pytest.mark.parametrize(
    ("query", "ids"),
    [
        ("", [3, 2, 1]),
        ("sort=verdict", [3, 2, 1]),
        ("q=billing", [2]),
        ("run_id=2", [2]),
        ("verdict=weak", [1]),
        ("target_market=eu", [3, 2]),
        ("confidence=high", []),
        ("competition=weak&verdict=promising", [3]),
        ("limit=1&offset=1", [2]),
    ],
)
def test_list(client: TestClient, query: str, ids: list[int]) -> None:
    page = client.get(f"/assessments?{query}").json()
    assert [assessment["id"] for assessment in page["items"]] == ids
    assert page["total"] == (3 if "limit" in query else len(ids))


def test_the_best_verdicts_come_first(client: TestClient, session: Session) -> None:
    session.get_one(Assessment, 1).verdict = Verdict.PROMISING
    session.get_one(Assessment, 1).confidence = Confidence.HIGH
    session.commit()
    page = client.get("/assessments?sort=verdict").json()
    assert [assessment["id"] for assessment in page["items"]] == [1, 3, 2]


def test_detail(client: TestClient) -> None:
    assessment = client.get("/assessments/1").json()
    assert assessment["idea"] == {"id": 1, "title": "Anvils"}
    assert assessment["rationale"] == REPORT["rationale"]
    assert assessment["report"]["blockers"] == REPORT["blockers"]
    assert client.get("/assessments/99").status_code == 404


@pytest.mark.parametrize(
    ("query", "titles"),
    [
        # Only the latest assessment of each idea counts.
        ("verdict=promising", ["Anvils"]),
        ("verdict=weak", []),
        ("verdict=uncertain", ["Billing"]),
        ("verdict=not_assessed", ["Candles"]),
    ],
)
def test_ideas_by_verdict(client: TestClient, query: str, titles: list[str]) -> None:
    page = client.get(f"/ideas?{query}").json()
    assert [idea["title"] for idea in page["items"]] == titles
    assert page["total"] == len(titles)


def test_an_idea_shows_its_assessments(client: TestClient) -> None:
    ideas = {idea["title"]: idea for idea in client.get("/ideas").json()["items"]}
    assert ideas["Anvils"]["latest_assessment"]["verdict"] == "promising"
    assert ideas["Candles"]["latest_assessment"] is None
    assessments = client.get("/ideas/1").json()["assessments"]
    assert [(one["id"], one["verdict"]) for one in assessments] == [(3, "promising"), (1, "weak")]


def test_launching_an_assessment(client: TestClient) -> None:
    body = {"action": "assess", "params": {"idea": 3, "target_market": "france"}}
    assert client.post("/runs", json=body).status_code == 201
    assert client.post("/runs", json=body).status_code == 409
    body["params"]["idea"] = 99
    assert client.post("/runs", json=body).status_code == 404
