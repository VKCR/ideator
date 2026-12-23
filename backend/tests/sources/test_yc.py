import json
from datetime import UTC, date, datetime
from pathlib import Path

import httpx
import pytest

import sources.yc
from sources.yc import YCombinator, latest_batches


@pytest.mark.parametrize(
    ("today", "expected"),
    [
        (date(2026, 12, 31), ["fall-2026", "summer-2026", "spring-2026"]),
        (date(2027, 1, 1), ["winter-2027", "fall-2026", "summer-2026"]),
        (date(2026, 9, 30), ["summer-2026", "spring-2026", "winter-2026"]),
    ],
)
def test_latest_batches(today: date, expected: list[str]) -> None:
    names = [
        "winter-2027",
        "unspecified",
        "winter-2026",
        "fall-2026",
        "spring-2026",
        "summer-2026",
        "summer-2005",
    ]
    assert latest_batches(names, today, 3) == expected


def make_client(fixtures: Path, batches: list[str]) -> httpx.Client:
    def respond(request: httpx.Request) -> httpx.Response:
        name = request.url.path.rsplit("/", 1)[-1]
        if name == "meta.json":
            urls = {batch: {"api": f"https://yc.test/batches/{batch}.json"} for batch in batches}
            return httpx.Response(200, json={"batches": urls})
        return httpx.Response(200, content=(fixtures / "yc" / name).read_bytes())

    return httpx.Client(transport=httpx.MockTransport(respond))


class FrozenDatetime(datetime):
    @classmethod
    def now(cls, tz: object = None) -> "FrozenDatetime":
        return cls(2026, 12, 23, tzinfo=UTC)


def test_fetch(fixtures: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sources.yc, "datetime", FrozenDatetime)
    with make_client(fixtures, ["fall-2026", "summer-2026"]) as client:
        items = list(YCombinator().fetch(client))

    companies = [item.company for item in items if item.company]
    names = [company.name for company in companies]
    assert names == ["Tire Swing", "Wingman Law", "Libra Robotics", "Klaus AI"]
    assert [item.active for item in items] == [True, True, True, False]
    first = items[0]
    assert first.url == "https://www.ycombinator.com/companies/tire-swing"
    assert companies[0].website == "https://gettireswing.com"
    assert first.published_at == datetime.fromtimestamp(1740473580, UTC)
    assert companies[1].aliases == ("Haven Law", "Helios Law")
    content = json.loads(first.content)
    assert content["batch"] == "Fall 2026"
    assert "affordable housing" in content["long_description"].lower()
    assert not {"team_size", "isHiring", "small_logo_thumb_url", "url"} & set(content)
    assert not {"regions", "stage"} & set(content)


def test_a_new_format_is_an_error(fixtures: Path) -> None:
    with make_client(fixtures, []) as client, pytest.raises(ValueError, match="No batch found"):
        list(YCombinator().fetch(client))
