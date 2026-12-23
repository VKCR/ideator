import json
from pathlib import Path

import httpx
import pytest

from sources.speedrun import Speedrun


def test_fetch(fixtures: Path) -> None:
    listing = (fixtures / "speedrun" / "companies.html").read_text()
    company = (fixtures / "speedrun" / "company.html").read_text()

    def respond(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/companies":
            cohort = request.url.params.get("cohort", "SR010")
            return httpx.Response(200, text=listing.replace("COHORT", cohort))
        # The other company has been removed since the list was made.
        found = request.url.path == "/companies/SR010-anvilio"
        return httpx.Response(200 if found else 404, text=company)

    requested: list[str] = []
    client = httpx.Client(
        transport=httpx.MockTransport(respond),
        event_hooks={"request": [lambda request: requested.append(str(request.url))]},
    )
    [item] = Speedrun().fetch(client)

    # The two latest cohorts.
    assert [url.partition("companies")[2] for url in requested] == [
        "",
        "?cohort=SR010",
        "/SR010-anvilio",
        "?cohort=SR009",
        "/SR009-anvilio",
    ]
    assert item.url == "https://speedrun.a16z.com/companies/SR010-anvilio"
    assert item.company
    assert (item.company.name, item.company.website) == ("Anvilio", "https://anvilio.test/")
    assert json.loads(item.content) == {
        "name": "Anvilio",
        "website": "https://anvilio.test/",
        "one_liner": "Smart anvils—$7M ARR.",
        "description": ["We rent anvils.", "They are smart."],
        "industries": ["Hardware", "Deep Tech & Tools"],
        "location": "Reno, Nevada",
        "cohort": "SR010",
        "founded_year": 2026,
        "accelerator": "a16z speedrun",
    }


@pytest.mark.parametrize(("old", "new"), [("COHORT", "SR010"), ('"slug"', '"id"')])
def test_a_cohort_that_is_not_shown_is_an_error(fixtures: Path, old: str, new: str) -> None:
    listing = (fixtures / "speedrun" / "companies.html").read_text().replace(old, new)
    company = (fixtures / "speedrun" / "company.html").read_text()

    def respond(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text=listing if request.url.path == "/companies" else company)

    with pytest.raises(ValueError):
        list(Speedrun().fetch(httpx.Client(transport=httpx.MockTransport(respond))))


def test_a_new_format_is_an_error() -> None:
    client = httpx.Client(
        transport=httpx.MockTransport(lambda request: httpx.Response(200, text="<html></html>"))
    )
    with pytest.raises(ValueError, match="format may have changed"):
        list(Speedrun().fetch(client))
