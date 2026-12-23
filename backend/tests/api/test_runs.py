from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from db.models import Action, Run, RunStatus

INGEST = {"action": "ingest"}
PRIVATE = {"action": "ingest", "params": {"url": "https://user:secret@acme.com"}}


def test_launch_and_get(client: TestClient) -> None:
    response = client.post("/runs", json=INGEST)
    assert response.status_code == 201
    run = response.json()
    assert (run["action"], run["status"], run["params"]) == ("ingest", "queued", {})
    assert client.get(f"/runs/{run['id']}").json() == run


def test_identical_run_is_refused_until_the_first_one_ends(
    client: TestClient, session: Session
) -> None:
    run_id = client.post("/runs", json=INGEST).json()["id"]
    assert client.post("/runs", json=INGEST).status_code == 409
    session.get_one(Run, run_id).status = RunStatus.SUCCEEDED
    session.commit()
    assert client.post("/runs", json=INGEST).status_code == 201


def test_a_page_and_the_sources_are_different_runs(client: TestClient) -> None:
    assert client.post("/runs", json=INGEST).status_code == 201
    page = INGEST | {"params": {"url": "https://acme.com"}}
    response = client.post("/runs", json=page)
    assert (response.status_code, response.json()["params"]) == (201, {"url": "https://acme.com/"})
    assert client.post("/runs", json=page).status_code == 409


def test_simultaneous_identical_requests_launch_one_run(client: TestClient) -> None:
    with ThreadPoolExecutor(8) as pool:
        codes = list(pool.map(lambda _: client.post("/runs", json=INGEST).status_code, range(8)))
    assert sorted(codes) == [201] + [409] * 7


@pytest.mark.parametrize(
    "body", [{"action": "unknown"}, {"action": "ingest", "params": {"x": 1}}, {}, PRIVATE]
)
def test_invalid_requests(client: TestClient, body: dict) -> None:
    assert client.post("/runs", json=body).status_code == 422


def test_list(client: TestClient, session: Session) -> None:
    for status in (RunStatus.FAILED, RunStatus.SUCCEEDED, RunStatus.FAILED, RunStatus.RUNNING):
        session.add(Run(action=Action.INGEST, params={}, status=status))
    session.commit()

    def ids(query: str) -> tuple[list[int], int]:
        page = client.get(f"/runs?{query}").json()
        return [run["id"] for run in page["items"]], page["total"]

    assert ids("") == ([4, 3, 2, 1], 4)
    assert ids("status=failed") == ([3, 1], 2)
    assert ids("status=failed&status=running&limit=1&offset=1") == ([3], 3)
    assert ids("action=mine") == ([], 0)


def test_unknown_run(client: TestClient) -> None:
    assert client.get("/runs/1").status_code == 404


@pytest.mark.parametrize(
    "path", ["/runs/99999999999999999999", "/runs?offset=99999999999999999999"]
)
def test_numbers_too_large_for_the_database(client: TestClient, path: str) -> None:
    assert client.get(path).status_code == 422
