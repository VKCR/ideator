from datetime import UTC, datetime

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from db.models import RawItem


def test_list_and_switch(client: TestClient, session: Session) -> None:
    changed_at = datetime(2026, 1, 2, tzinfo=UTC)
    session.add(RawItem(source="yc", url="https://a.test", content="", updated_at=changed_at))
    session.commit()

    source = client.get("/sources").json()[0]
    assert (source["name"], source["enabled"], source["item_count"]) == ("yc", True, 1)
    assert datetime.fromisoformat(source["last_change_at"]) == changed_at

    for enabled in (False, True):
        response = client.patch("/sources/yc", json={"enabled": enabled})
        assert response.json()["enabled"] is enabled
        assert client.get("/sources").json()[0]["enabled"] is enabled


def test_unknown_source(client: TestClient) -> None:
    assert client.patch("/sources/nope", json={"enabled": True}).status_code == 404
