from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path

import httpx
import pytest

from sources.alleywatch import AlleyWatch
from sources.eu_startups import EUStartups

TODAY = datetime.now(UTC)


def make_client(respond: Callable[[int], httpx.Response]) -> tuple[httpx.Client, list[int]]:
    """A site whose feed has numbered pages, and the numbers of those that were opened."""
    opened: list[int] = []

    def handle(request: httpx.Request) -> httpx.Response:
        opened.append(int(request.url.params.get("paged", 1)))
        return respond(opened[-1])

    return httpx.Client(transport=httpx.MockTransport(handle)), opened


def feed(*articles: tuple[str, int]) -> httpx.Response:
    """A page of articles, each with its title and its age in days."""
    items = "".join(
        f"<item><title>{title}</title><link>https://news.test/{title.replace(' ', '-')}</link>"
        f"<pubDate>{TODAY - timedelta(days=age):%a, %d %b %Y %H:%M:%S} +0000</pubDate>"
        "<description>Text</description></item>"
        for title, age in articles
    )
    return httpx.Response(200, text=f'<rss version="2.0"><channel>{items}</channel></rss>')


def titles(source: EUStartups | AlleyWatch, client: httpx.Client) -> list[str]:
    return [item.content.partition("\n")[0] for item in source.fetch(client)]


def test_an_article(fixtures: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(EUStartups, "days", 100_000)
    page = (fixtures / "eu_startups" / "feed.xml").read_bytes()
    client, _ = make_client(
        lambda number: httpx.Response(200 if number == 1 else 404, content=page)
    )
    [article] = EUStartups().fetch(client)
    assert article.company is None
    assert article.url == (
        "https://www.eu-startups.com/2026/12/colognes-anvilio-secures-e6-million-for-smart-anvils/"
    )
    assert article.published_at == datetime(2026, 12, 11, 9, 51, 54, tzinfo=UTC)
    assert article.content.startswith("Cologne’s Anvilio secures €6 million for smart anvils\n\n")
    assert "a Series A round of €6 million & plans" in article.content
    assert "appeared first" not in article.content
    assert article.content.endswith("before 2028.")
    assert article.links[0] == "https://www.anvilio.test/about"


def test_older_pages_are_read_until_the_first_day_to_cover() -> None:
    pages = [
        feed(("A", 0), ("B", 50)),
        feed(("C", 80), ("D", 95)),
        feed(("E", 96)),
        feed(("F", 99)),
    ]
    client, opened = make_client(lambda number: pages[number - 1])
    assert titles(EUStartups(), client) == ["A", "B", "C"]
    assert opened == [1, 2, 3]


def test_an_unusable_entry_is_left_out() -> None:
    good = feed(("A", 0), ("B", 1)).text
    date = f"<pubDate>{TODAY:%a, %d %b %Y %H:%M:%S} +0000</pubDate>"
    bad = [
        f"<item><link>https://news.test/x</link>{date}</item>",
        f"<item><title>X</title>{date}</item>",
        f"<item><title>X</title><link></link>{date}</item>",
        "<item><title>X</title><link>https://news.test/x</link><pubDate>Soon</pubDate></item>",
        "<item></item>",
    ]
    page = good.replace("<channel>", "<channel>" + "".join(bad))
    client, _ = make_client(lambda number: httpx.Response(200 if number == 1 else 404, text=page))
    assert titles(EUStartups(), client) == ["A", "B"]

    unusable = f'<rss version="2.0"><channel>{"".join(bad)}</channel></rss>'
    client, _ = make_client(lambda number: httpx.Response(200, text=unusable))
    with pytest.raises(ValueError, match="format may have changed"):
        titles(EUStartups(), client)


def test_an_interview(fixtures: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(AlleyWatch, "days", 100_000)
    page = (fixtures / "alleywatch" / "feed.xml").read_bytes()
    client, _ = make_client(
        lambda number: httpx.Response(200 if number == 1 else 404, content=page)
    )
    [interview] = AlleyWatch().fetch(client)
    assert interview.content.startswith("Anvilio Raises $7.5M to Give Blacksmiths Control\n\n")
    # Only the site's own footer is removed.
    assert "The post office is a client." in interview.content
    assert "What’s your business model?" in interview.content
    assert "appeared first" not in interview.content


@pytest.mark.parametrize(
    ("source", "title"),
    [
        (EUStartups(), "Roundup raises €5 million to kill weeds"),
        (AlleyWatch(), "Acme Raises $50M in One of the Largest Seed Rounds Ever"),
    ],
)
def test_articles_that_look_like_round_ups_are_kept(
    source: EUStartups | AlleyWatch, title: str
) -> None:
    client, _ = make_client(lambda number: feed((title, 0)))
    assert titles(source, client) == [title]


def test_the_last_page_ends_the_feed() -> None:
    client, _ = make_client(lambda number: feed(("A", 0)) if number == 1 else httpx.Response(404))
    assert titles(EUStartups(), client) == ["A"]


def test_a_site_that_always_sends_the_same_page() -> None:
    client, opened = make_client(lambda number: feed(("A", 0)))
    assert titles(EUStartups(), client) == ["A"]
    assert opened == [1, 2]


@pytest.mark.parametrize(
    "response", [httpx.Response(200, text="<html>Hello</html>"), httpx.Response(404)]
)
def test_a_missing_feed_is_an_error(response: httpx.Response) -> None:
    client, _ = make_client(lambda number: response)
    with pytest.raises((ValueError, httpx.HTTPError)):
        titles(EUStartups(), client)


@pytest.mark.parametrize(
    ("source", "round_up"),
    [
        (EUStartups(), "Weekly funding round-up! All of the European rounds (Dec. 14)"),
        (AlleyWatch(), "The New York Tech Daily Funding Report: 12/21/2026"),
        (AlleyWatch(), "The October 2026 US Venture Capital Funding Report"),
        (AlleyWatch(), "The 10 Largest NYC Tech Startup Funding Rounds of October 2026"),
    ],
)
def test_round_ups_are_left_out(source: EUStartups | AlleyWatch, round_up: str) -> None:
    page = feed((round_up, 0), ("Acme raises 5M to report on anvils", 0))
    client, _ = make_client(lambda number: page if number == 1 else httpx.Response(404))
    assert titles(source, client) == ["Acme raises 5M to report on anvils"]
