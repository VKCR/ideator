import json
from pathlib import Path

import httpx
import pytest

from sources.antler import Antler
from sources.base import ScrapedItem


def make_client(content: bytes) -> httpx.Client:
    return httpx.Client(
        transport=httpx.MockTransport(lambda request: httpx.Response(200, content=content))
    )


def test_fetch(fixtures: Path) -> None:
    page = (fixtures / "antler" / "portfolio.html").read_bytes()
    # The first company is on the page twice.
    [anvilio, forge] = Antler().fetch(make_client(page))
    assert anvilio.url == "https://www.antler.co/portfolio#anvilio-1a"
    assert anvilio.active
    assert anvilio.company
    assert (anvilio.company.name, anvilio.company.website) == ("Anvilio", "https://anvilio.test/en")
    assert json.loads(anvilio.content) == {
        "name": "Anvilio",
        "website": "https://anvilio.test/en",
        "description": "Smart anvils for blacksmiths & farriers.",
        "country": "Sweden",
        "sectors": ["Industrials", "Craft & Tools"],
        "latest_funding_round": "Series A",
        "incubator": "Antler",
        "in_business": True,
    }
    assert not forge.active
    assert forge.company
    assert (forge.company.name, forge.company.aliases) == ("Forge", ("Bellows",))
    assert forge.company.website is None


def test_only_a_closure_changes_the_content(fixtures: Path) -> None:
    page = (fixtures / "antler" / "portfolio.html").read_text()

    def fetch(status: str) -> ScrapedItem:
        changed = page.replace("Actively Fundraising", status).replace("Sweden", "DEFAULT")
        return next(iter(Antler().fetch(make_client(changed.encode()))))

    building, raising = fetch("Company Building Mode"), fetch("Preparing to Fundraise")
    closed = fetch("Company Wind Down Mode")
    assert building == raising
    assert json.loads(building.content)["country"] is None
    assert building.active and not closed.active
    # Otherwise, the closure of a known company would go unnoticed.
    assert building.content != closed.content


@pytest.mark.parametrize(
    ("title", "name", "aliases"),
    [
        ("Pacer (fka Kuaay)", "Pacer", ("Kuaay",)),
        ("Wharf fka Dots", "Wharf", ("Dots",)),
        ("CarbonPilot (dba Valorize Systems)", "CarbonPilot", ("Valorize Systems",)),
        ("Fueled (Acquired by OpenSend)", "Fueled (Acquired by OpenSend)", ()),
        ("Formerly", "Formerly", ()),
    ],
)
def test_former_names(title: str, name: str, aliases: tuple[str, ...]) -> None:
    card = (
        f'<article data-filter-item data-ph-capture-attribute-company="{title}" '
        'data-ph-capture-attribute-company_id="1"></article>'
    )
    [item] = Antler().fetch(make_client(f"<html><body>{card}</body></html>".encode()))
    assert item.company
    assert (item.company.name, item.company.aliases) == (name, aliases)


@pytest.mark.parametrize("page", [b"", b"<html><body><p>Hello</p></body></html>"])
def test_a_new_format_is_an_error(page: bytes) -> None:
    with pytest.raises(ValueError, match="No company found"):
        Antler().fetch(make_client(page))
