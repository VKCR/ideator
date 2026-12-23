from datetime import date

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from db.models import FundingStage, RawItem, Startup, now


@pytest.fixture(autouse=True)
def startups(session: Session) -> None:
    item = RawItem(source="yc", url="https://dir.test/acme", content="", updated_at=now())
    acme = Startup(
        name="Acme",
        aliases=["Old Forge", "École"],
        one_liner="Sells anvils 100% online",
        vertical="retail_ecommerce",
        hq_country="US",
        incubator="YC F26",
        funding_stage=FundingStage.SEED,
        total_raised=10,
        updated_at=now(),
        items=[item],
    )
    globex = Startup(
        name="globex",
        one_liner="Ships parcels",
        vertical="logistics",
        hq_country="FR",
        total_raised=20,
        last_funded_at=date(2026, 1, 1),
        updated_at=now(),
    )
    pending = Startup(name="Pending", hq_country="DE")
    session.add_all([acme, globex, pending])
    session.commit()


@pytest.mark.parametrize(
    ("query", "names"),
    [
        ("", ["globex", "Acme"]),
        ("sort=name", ["Acme", "globex"]),
        ("sort=raised", ["globex", "Acme"]),
        ("sort=funded", ["globex", "Acme"]),
        ("q=ANVILS sells", ["Acme"]),
        ("q=forge", ["Acme"]),
        ("q=école", ["Acme"]),
        ("q=[", []),
        ("q=100%25", ["Acme"]),
        ("q=%25", ["Acme"]),
        ("q=pending", []),
        ("vertical=logistics", ["globex"]),
        ("country=US&funding_stage=seed", ["Acme"]),
        ("country=FR&funding_stage=seed", []),
        ("incubator=YC F26", ["Acme"]),
        ("limit=1&offset=1", ["Acme"]),
    ],
)
def test_list(client: TestClient, query: str, names: list[str]) -> None:
    page = client.get(f"/startups?{query}").json()
    assert [startup["name"] for startup in page["items"]] == names
    assert page["total"] == (2 if "limit" in query else len(names))


def test_filters(client: TestClient) -> None:
    assert client.get("/startups/filters").json() == {
        "countries": ["FR", "US"],
        "incubators": ["YC F26"],
    }


def test_detail(client: TestClient) -> None:
    acme = client.get("/startups/1").json()
    assert (acme["name"], acme["aliases"]) == ("Acme", ["Old Forge", "École"])
    assert [item["url"] for item in acme["items"]] == ["https://dir.test/acme"]
    assert "embedding" not in acme


@pytest.mark.parametrize("startup_id", [3, 99])
def test_startups_without_a_profile_are_unknown(client: TestClient, startup_id: int) -> None:
    assert client.get(f"/startups/{startup_id}").status_code == 404


def test_a_search_that_is_too_long(client: TestClient) -> None:
    assert client.get("/startups", params={"q": "a " * 1100}).status_code == 422
