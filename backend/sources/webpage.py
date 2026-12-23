"""Fetches a page pasted by the user and extracts its text."""

import codecs
import re
import socket
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from ipaddress import ip_address
from typing import Any
from urllib.parse import urljoin

import httpx
import trafilatura
from pydantic import HttpUrl, ValidationError

from errors import RunError

MAX_BYTES = 5_000_000
MAX_SECONDS = 60
MAX_REDIRECTS = 5
# Enough for any product page or article, and a limit on what the models are paid to read.
MAX_CHARACTERS = 30_000
# Below this, the page is most likely an error, a login form or filled in by JavaScript.
MIN_CHARACTERS = 80
SHORT_TEXT = 2000

# Parameters that only say where a link was found.
TRACKING = ("utm_", "fbclid=", "gclid=")
# In a meta tag, or in the first line of XHTML.
DECLARED_CHARSET = re.compile(
    rb"<meta\b[^>]*?\bcharset\s*=\s*[\"']?\s*([\w-]+)"
    rb"|^\s*<\?xml[^>]*?\bencoding\s*=\s*[\"']([\w-]+)",
    re.IGNORECASE,
)
COMMENT = re.compile(rb"<!--.*?(?:-->|$)", re.DOTALL)
# From the structured data that search engines read.
DATE_PUBLISHED = re.compile(r'"datePublished"\s*:\s*"(\d{4}-\d{2}-\d{2})')


@dataclass(frozen=True)
class WebPage:
    # The address reached after any redirect.
    url: str
    content: str
    links: tuple[str, ...]
    published_at: datetime | None = None


def clean_address(url: str) -> str:
    """Write the same page's address in a single way, without what doesn't change the page."""
    # What follows the # is a place in the page.
    address, _, query = url.partition("#")[0].partition("?")
    kept = [part for part in query.split("&") if part and not part.startswith(TRACKING)]
    address = f"{address}?{'&'.join(kept)}" if kept else address
    try:
        return str(HttpUrl(address))
    except ValidationError:
        return address


def new_page_client() -> httpx.Client:
    # Redirects are followed by hand to check each address. A proxy would hide the address reached.
    return httpx.Client(
        timeout=20,
        follow_redirects=False,
        trust_env=False,
        headers={
            "User-Agent": "Mozilla/5.0 (compatible; Ideator)",
            "Accept": "text/html,application/xhtml+xml,text/plain;q=0.9",
        },
    )


def fetch_page(client: httpx.Client, url: str) -> WebPage:
    """Fetch a public web page. Raises a RunError if it can't be opened or has no text."""
    try:
        final_url, content_type, body = _download(client, url)
    except (httpx.HTTPError, httpx.InvalidURL) as error:
        raise RunError(f"Could not open {url}: {str(error) or type(error).__name__}") from error
    if content_type == "text/plain":
        text = body if isinstance(body, str) else body.decode(errors="replace")
        page = WebPage(final_url, text.strip()[:MAX_CHARACTERS], ())
    else:
        page = _extract(final_url, body)
    if len(page.content) < MIN_CHARACTERS:
        raise RunError(
            f"Found no text to read on {final_url}. It may need a login or only work in a browser"
        )
    return page


def _download(client: httpx.Client, url: str) -> tuple[str, str, str | bytes]:
    """The address reached, its type and its content, decoded if the page says how."""
    deadline = time.monotonic() + MAX_SECONDS
    request = client.build_request("GET", url)
    for _ in range(MAX_REDIRECTS + 1):
        if time.monotonic() > deadline:
            break
        _check_address(request.url)
        response = client.send(request, stream=True)
        try:
            _check_connection(response)
            if response.next_request:
                request = response.next_request
                continue
            if response.is_error:
                raise RunError(f"Could not open {url}: the site answered {response.status_code}")
            content_type = response.headers.get("content-type", "text/html").partition(";")[0]
            content_type = content_type.strip().lower()
            if content_type not in ("text/html", "application/xhtml+xml", "text/plain"):
                raise RunError(f"{url} is not a web page ({content_type})")
            body = bytearray()
            for chunk in response.iter_bytes():
                body += chunk
                if len(body) > MAX_BYTES:
                    raise RunError(f"{url} is too large")
                if time.monotonic() > deadline:
                    raise RunError(f"{url} takes too long to load")
            url = clean_address(str(response.url))
            return url, content_type, _decode(bytes(body), response.charset_encoding, content_type)
        finally:
            response.close()
    raise RunError(f"Could not open {url}: too many redirects, or too slow ones")


def _decode(body: bytes, charset: str | None, content_type: str) -> str | bytes:
    # A byte order mark at the start of the page wins over what is declared.
    if body.startswith(codecs.BOM_UTF8):
        return body.decode("utf-8-sig", errors="replace")
    if body.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
        return body.decode("utf-16", errors="replace")
    start = COMMENT.sub(b"", body[:2048])
    if not charset and "html" in content_type and (declared := DECLARED_CHARSET.search(start)):
        name = (declared[1] or declared[2]).decode()
        # The declaration could not have been read if the page were really in UTF-16.
        charset = "utf-8" if name.lower().startswith("utf-16") else name
    if not charset:
        return body
    try:
        name = codecs.lookup(charset).name
        # Like browsers, since sites often give the name of a smaller, older encoding.
        name = {"iso8859-1": "cp1252", "ascii": "cp1252", "gb2312": "gb18030"}.get(name, name)
        return body.decode(name, errors="replace")
    except (LookupError, UnicodeError):
        return body


def _check_address(url: httpx.URL) -> None:
    """Refuse anything but public web addresses, so that a page can't lead to the local network."""
    if url.scheme not in ("http", "https") or not url.host:
        raise RunError(f"{url} is not a web address")
    try:
        found = socket.getaddrinfo(url.host, url.port or url.scheme, type=socket.SOCK_STREAM)
    except (OSError, UnicodeError) as error:
        raise RunError(f"Could not find the site {url.host}") from error
    for *_, address in found:
        _check_public(str(address[0]), url.host)


def _check_connection(response: httpx.Response) -> None:
    """Check the address reached, since the name may lead elsewhere than it did a moment ago."""
    stream = response.extensions.get("network_stream")
    address = stream.get_extra_info("server_addr") if stream else None
    if address:
        _check_public(address[0], response.url.host)


def _check_public(address: str, host: str) -> None:
    if not ip_address(address.partition("%")[0]).is_global:
        raise RunError(f"{host} is not a public site")


def _extract(url: str, body: str | bytes) -> WebPage:
    tree = trafilatura.load_html(body)
    if tree is None:
        return WebPage(url, "", ())
    title = " ".join((tree.findtext(".//title") or "").split())
    links = _links(url, tree)
    published_at = _published_at(tree)
    document = trafilatura.bare_extraction(
        tree, url=url, with_metadata=True, favor_recall=True, include_comments=False
    )
    if document is None or isinstance(document, dict):
        return WebPage(url, title, links)
    text = document.text or ""
    if len(text) < SHORT_TEXT:
        # Looking for an article finds little on most home pages, so take everything they show.
        text = max(text, trafilatura.html2txt(body), key=len)
    parts = [
        " ".join(part.split()) for part in (title, document.title, document.description) if part
    ]
    return WebPage(
        url=url,
        content="\n\n".join(dict.fromkeys([*parts, text])).strip()[:MAX_CHARACTERS],
        links=links,
        published_at=published_at,
    )


def links_in(url: str, html: str) -> tuple[str, ...]:
    tree = trafilatura.load_html(html)
    return () if tree is None else _links(url, tree)


def _links(url: str, tree: Any) -> tuple[str, ...]:
    links = dict.fromkeys(_absolute(url, str(link)) for link in tree.xpath("//a/@href"))
    return tuple(link for link in links if link.startswith(("http://", "https://")))


def _absolute(url: str, link: str) -> str:
    try:
        return urljoin(url, link.strip())
    except ValueError:
        return ""


def _published_at(tree: Any) -> datetime | None:
    """The date the page declares. One found in its text could be about anything."""
    declared = [
        str(date) for date in tree.xpath("//meta[@property='article:published_time']/@content")
    ]
    for data in tree.xpath("//script[@type='application/ld+json']/text()"):
        declared += DATE_PUBLISHED.findall(data)
    for text in declared:
        try:
            date = datetime.fromisoformat(text[:10]).replace(tzinfo=UTC)
        except ValueError:
            continue
        if date <= datetime.now(UTC):
            return date
    return None
