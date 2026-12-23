import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from db.models import Action, Idea, Market, Run, Startup, now
from tests.samples import IDEA


@pytest.fixture(autouse=True)
def ideas(session: Session) -> None:
    acme = Startup(name="Acme", one_liner="Sells anvils", updated_at=now())
    runs = [Run(action=Action.MINE, params={}) for _ in range(2)]
    session.add_all(runs)
    session.flush()
    for title, market, run in (
        ("Émargement for notaries", Market.FRANCE, runs[0]),
        ("Billing for plumbers", Market.EU, runs[1]),
    ):
        values = IDEA | {"title": title, "target_market": market}
        session.add(Idea(**values, lens="geographic_arbitrage", run=run, inspirations=[acme]))
        session.flush()
    session.commit()


@pytest.mark.parametrize(
    ("query", "titles"),
    [
        ("", ["Billing for plumbers", "Émargement for notaries"]),
        ("sort=title", ["Billing for plumbers", "Émargement for notaries"]),
        ("q=émargement NOTARIES", ["Émargement for notaries"]),
        ("target_market=eu", ["Billing for plumbers"]),
        ("lens=other", []),
        ("run_id=1", ["Émargement for notaries"]),
        ("limit=1&offset=1", ["Émargement for notaries"]),
    ],
)
def test_list(client: TestClient, query: str, titles: list[str]) -> None:
    page = client.get(f"/ideas?{query}").json()
    assert [idea["title"] for idea in page["items"]] == titles
    assert page["total"] == (2 if "limit" in query else len(titles))


def test_detail(client: TestClient) -> None:
    idea = client.get("/ideas/1").json()
    assert (idea["problem"], idea["run_id"]) == (IDEA["problem"], 1)
    assert idea["inspirations"] == [{"id": 1, "name": "Acme", "one_liner": "Sells anvils"}]
    assert client.get("/ideas/99").status_code == 404


def test_the_sources_of_an_idea(client: TestClient, session: Session) -> None:
    assert client.get("/ideas/1").json()["sources"] == []
    page = {"number": 1, "title": "The law", "url": "https://gov.example/law"}
    session.get_one(Idea, 1).sources = [page]
    session.commit()
    assert client.get("/ideas/1").json()["sources"] == [page]


def test_a_startup_lists_the_ideas_it_inspired(client: TestClient) -> None:
    ideas = client.get("/startups/1").json()["ideas"]
    assert [idea["title"] for idea in ideas] == ["Billing for plumbers", "Émargement for notaries"]


def test_lenses(client: TestClient) -> None:
    lenses = client.get("/lenses").json()
    assert [lens["name"] for lens in lenses] == [
        "geographic_arbitrage",
        "vertical_swap",
        "trend_cluster",
        "enabler_swap",
        "bundle",
    ]
    lens = lenses[0]
    assert lens["parameters"]["properties"]["target_market"]["enum"] == ["france", "eu"]
    assert lens["parameters"]["properties"]["startups"]["format"] == "startups"
    assert lens["parameters"]["properties"]["count"]["hidden_with_startups"] is True


def test_launching_a_lens(client: TestClient) -> None:
    body = {"action": "mine", "params": {"lens": "geographic_arbitrage"}}
    response = client.post("/runs", json=body)
    assert response.status_code == 201
    assert response.json()["params"] == {
        "lens": "geographic_arbitrage",
        "params": {"target_market": "france", "startups": [], "theme": ""},
        "force": False,
    }
    # The same run, written differently.
    body["params"]["params"] = {"target_market": "france"}
    assert client.post("/runs", json=body).status_code == 409
    body["params"]["force"] = True
    assert client.post("/runs", json=body).status_code == 201
    body["params"]["lens"] = "unknown"
    assert client.post("/runs", json=body).status_code == 422
