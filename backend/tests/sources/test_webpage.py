import itertools
import socket
from collections.abc import Callable
from datetime import date
from pathlib import Path

import httpx
import pytest

from actions.ingest import Params
from errors import RunError
from sources import webpage
from sources.webpage import fetch_page

ADDRESSES = {"acme.com": "93.184.215.14", "local.test": "127.0.0.1", "router.test": "192.168.1.1"}
TEXT = "Acme sends the invoices of plumbers. " * 5


@pytest.fixture(autouse=True)
def names(monkeypatch: pytest.MonkeyPatch) -> None:
    def resolve(host: str, *_: object, **__: object) -> list:
        if host not in ADDRESSES:
            raise socket.gaierror
        return [(0, 0, 0, "", (ADDRESSES[host], 0))]

    monkeypatch.setattr(webpage.socket, "getaddrinfo", resolve)


def fetch(url: str, handler: Callable[[httpx.Request], httpx.Response]) -> webpage.WebPage:
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        return fetch_page(client, url)


def text(body: str | bytes = TEXT, content_type: str = "text/plain") -> httpx.Response:
    return httpx.Response(200, content=body, headers={"content-type": content_type})


def test_the_text_and_links_of_a_page(fixtures: Path) -> None:
    html = (fixtures / "pages" / "home.html").read_bytes()
    page = fetch("https://acme.com", lambda _: text(html, "text/html; charset=utf-8"))
    assert page.content.startswith("Acme – Invoicing for plumbers")
    assert "Acme sends the invoices of plumbers." in page.content
    assert "from 10 euros a month" in page.content
    assert "clutter" not in page.content
    assert page.published_at is None
    assert page.links == (
        "https://acme.com/pricing",
        "https://app.acme.com",
        "https://x.com/acme",
    )


@pytest.mark.parametrize(
    ("head", "expected"),
    [
        (
            '<meta property="article:published_time" content="2026-03-04T10:00:00Z">',
            date(2026, 3, 4),
        ),
        (
            '<script type="application/ld+json">{"datePublished": "2026-03-04"}</script>',
            date(2026, 3, 4),
        ),
        ('<meta property="article:published_time" content="2999-03-04">', None),
        ('<meta property="article:published_time" content="yesterday">', None),
    ],
)
def test_the_publication_date(head: str, expected: date | None) -> None:
    html = f"<html><head>{head}</head><body><p>{TEXT}</p></body></html>"
    page = fetch("https://acme.com/1", lambda _: text(html, "text/html"))
    assert (page.published_at and page.published_at.date()) == expected


@pytest.mark.parametrize("content_type", ["text/html", "text/plain"])
@pytest.mark.parametrize(
    ("charset", "encoding"), [("iso-8859-1", "cp1252"), ("us-ascii", "cp1252"), ("utf-8", "utf-8")]
)
def test_the_encoding_given_by_the_site_is_used(
    content_type: str, charset: str, encoding: str
) -> None:
    text_sent = f"Société générée, 10 € l’unité. {TEXT}"
    body = f"<html><head></head><body><p>{text_sent}</p></body></html>".encode(encoding)
    page = fetch("https://acme.com", lambda _: text(body, f"{content_type}; charset={charset}"))
    assert "Société générée, 10 € l’unité" in page.content


@pytest.mark.parametrize(
    "head",
    [
        '<html><head><meta charset="iso-8859-1">',
        '<html><head><meta http-equiv="Content-Type" content="text/html; charset=ISO-8859-1">',
        '<?xml version="1.0" encoding="ISO-8859-1"?><html xmlns="http://www.w3.org/1999/xhtml"><head>',
    ],
)
def test_the_encoding_given_by_the_page_is_used(head: str) -> None:
    body = f"{head}</head><body><p>Société, 10 € l’unité. {TEXT}</p></body></html>".encode("cp1252")
    page = fetch("https://acme.com", lambda _: text(body, "text/html"))
    assert "Société, 10 € l’unité" in page.content


@pytest.mark.parametrize(
    "head",
    [
        '<html><head><script src="a.js" charset="iso-8859-1"></script><meta charset="utf-8">',
        '<html><head><link href="/a.css?encoding=latin1">',
        '<html><head></head><body><form accept-charset="iso-8859-1"></form>',
        '<html><head><!-- <meta charset="iso-8859-1"> --><meta charset="utf-8">',
        '<html><head><meta charset="utf-16">',
        '<?xml version="1.0" encoding="utf-16"?><html xmlns="http://www.w3.org/1999/xhtml"><head>',
    ],
)
def test_misleading_encodings_are_ignored(head: str) -> None:
    body = f"{head}</head><body><p>Société, 10 € l’unité. {TEXT}</p></body></html>".encode()
    page = fetch("https://acme.com", lambda _: text(body, "text/html"))
    assert "Société, 10 € l’unité" in page.content


@pytest.mark.parametrize("encoding", ["utf-8-sig", "utf-16"])
@pytest.mark.parametrize("content_type", ["text/html", "text/plain", "text/plain; charset=latin1"])
def test_a_byte_order_mark_wins(encoding: str, content_type: str) -> None:
    sent = f"Société. {TEXT}".strip()
    if content_type == "text/html":
        body = f"<html><head></head><body><p>{sent}</p></body></html>"
    else:
        body = sent
    page = fetch("https://acme.com", lambda _: text(body.encode(encoding), content_type))
    assert page.content == sent


def test_chinese_pages_are_read_with_the_full_encoding() -> None:
    body = f"朱镕基 {TEXT}".encode("gb18030")
    page = fetch("https://acme.com", lambda _: text(body, "text/plain; charset=gb2312"))
    assert "朱镕基" in page.content


def test_a_plain_text_that_quotes_an_encoding() -> None:
    body = f'<meta charset="iso-8859-1"> Société. {TEXT}'.encode()
    page = fetch("https://acme.com", lambda _: text(body, "text/plain"))
    assert "Société" in page.content


def test_an_unknown_encoding_is_ignored() -> None:
    page = fetch("https://acme.com", lambda _: text(TEXT, "text/plain; charset=unheard-of"))
    assert page.content == TEXT.strip()


def test_what_is_read_is_limited(monkeypatch: pytest.MonkeyPatch) -> None:
    html = f"<html><head></head><body><article><p>{TEXT * 1000}</p></article></body></html>"
    page = fetch("https://acme.com", lambda _: text(html, "text/html"))
    assert len(page.content) == webpage.MAX_CHARACTERS
    monkeypatch.setattr(webpage, "MAX_SECONDS", -1)
    with pytest.raises(RunError, match="too slow"):
        fetch("https://acme.com", lambda _: text())


def test_a_page_that_never_ends(monkeypatch: pytest.MonkeyPatch) -> None:
    clock = itertools.count(step=webpage.MAX_SECONDS / 4)
    monkeypatch.setattr(webpage.time, "monotonic", lambda: next(clock))
    endless = httpx.Response(
        200, content=itertools.repeat(b"x"), headers={"content-type": "text/plain"}
    )
    with pytest.raises(RunError, match="takes too long"):
        fetch("https://acme.com", lambda _: endless)


@pytest.mark.parametrize(
    ("location", "address"),
    [
        ("/home?utm_source=x&id=1#top", "https://acme.com/home?id=1"),
        ("https://acme.com", "https://acme.com/"),
        ("https://acme.com?utm_source=x&gclid=1", "https://acme.com/"),
        ("https://ACME.com?id=1", "https://acme.com/?id=1"),
    ],
)
def test_the_address_reached_is_written_like_a_pasted_one(location: str, address: str) -> None:
    def answer(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/short":
            return httpx.Response(301, headers={"location": location})
        return text()

    assert fetch("https://acme.com/short", answer).url == address
    assert str(Params.model_validate({"url": address}).url) == address


def test_redirects_are_followed() -> None:
    def answer(request: httpx.Request) -> httpx.Response:
        if request.url.scheme == "http":
            return httpx.Response(301, headers={"location": "https://acme.com/home"})
        return text()

    page = fetch("http://acme.com", answer)
    assert (page.url, page.content) == ("https://acme.com/home", TEXT.strip())


@pytest.mark.parametrize(
    "url", ["http://local.test", "http://router.test/admin", "http://unknown.test"]
)
def test_only_public_sites_are_opened(url: str) -> None:
    requested = []

    def answer(request: httpx.Request) -> httpx.Response:
        requested.append(request.url.host)
        if request.url.host == "acme.com":
            return httpx.Response(302, headers={"location": url})
        return text()

    with pytest.raises(RunError, match="not a public site|Could not find"):
        fetch(url, answer)
    # A redirect must not get around the check.
    with pytest.raises(RunError, match="not a public site|Could not find"):
        fetch("https://acme.com", answer)
    assert requested == ["acme.com"]


def test_the_address_reached_is_checked_too() -> None:
    class Stream:
        def get_extra_info(self, _: str) -> tuple[str, int]:
            return ("10.0.0.1", 443)

    response = text()
    response.extensions["network_stream"] = Stream()
    with pytest.raises(RunError, match="not a public site"):
        fetch("https://acme.com", lambda _: response)


@pytest.mark.parametrize(
    ("response", "error"),
    [
        (httpx.Response(404), "answered 404"),
        (httpx.Response(302, headers={"location": "https://acme.com"}), "too many redirects"),
        (httpx.Response(302, headers={"location": "file:///etc/passwd"}), "not a web address|open"),
        (text(b"%PDF", "application/pdf"), "not a web page"),
        (text(b"x" * (webpage.MAX_BYTES + 1)), "too large"),
        (text("<html><body></body></html>", "text/html"), "Found no text"),
        (text("", "text/html"), "Found no text"),
    ],
)
def test_pages_that_cannot_be_read(response: httpx.Response, error: str) -> None:
    with pytest.raises(RunError, match=error):
        fetch("https://acme.com", lambda _: response)


def test_a_site_that_does_not_answer() -> None:
    def answer(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectTimeout("")

    with pytest.raises(RunError, match="Could not open https://acme.com: ConnectTimeout"):
        fetch("https://acme.com", answer)
