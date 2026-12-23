"""The portfolio of Antler, an investor that starts companies in many countries."""

import json
import re
from collections.abc import Iterable
from typing import Any

import httpx
import trafilatura

from sources.base import Company, ScrapedItem

PORTFOLIO = "https://www.antler.co/portfolio"
CLOSED = "Company Wind Down Mode"
NO_COUNTRY = "DEFAULT"
# Such as "Acme (formerly Globex)" or "Acme fka Globex".
FORMER_NAME = re.compile(
    r"^(?P<name>.+?)\s*\(?\b(?:fka|formerly|dba)\s+(?P<other>[^()]+?)\)?$", re.IGNORECASE
)


class Antler:
    name = "antler"
    label = "Antler"
    description = "Early-stage companies from every continent, backed by the investor Antler."

    def fetch(self, client: httpx.Client) -> Iterable[ScrapedItem]:
        tree = trafilatura.load_html(client.get(PORTFOLIO).raise_for_status().content)
        cards = [] if tree is None else tree.xpath("//article[@data-filter-item]")
        # The companies put forward at the top of the page are listed again below.
        items = {item.url: item for item in map(_to_item, cards) if item}
        if not items:
            raise ValueError("No company found: the page's format may have changed")
        return items.values()


def _to_item(card: Any) -> ScrapedItem | None:
    id = card.get("data-ph-capture-attribute-company_id")
    title = " ".join((card.get("data-ph-capture-attribute-company") or "").split())
    if not id or not title:
        return None
    former = FORMER_NAME.match(title)
    name, aliases = (former["name"], (former["other"],)) if former else (title, ())
    website = next(iter(card.xpath("./a[contains(@class, 'company_visual')]/@href")), None)
    texts = card.xpath(".//*[contains(@class, 'clamp-text')]")
    sectors = card.get("data-filter-sectors") or ""
    country = card.get("data-filter-country")
    # The other statuses say whether it is raising funds, which changes without saying much.
    active = card.get("data-filter-fundraisingstatus") != CLOSED
    content = {
        "name": title,
        "website": website,
        "description": " ".join(texts[0].text_content().split()) if texts else None,
        "country": None if country == NO_COUNTRY else country,
        "sectors": [sector for sector in sectors.split("|") if sector],
        "latest_funding_round": card.get("data-filter-lastround"),
        "incubator": "Antler",
        "in_business": active,
    }
    return ScrapedItem(
        # The companies have no page of their own.
        url=f"{PORTFOLIO}#{id}",
        content=json.dumps(content, ensure_ascii=False, indent=2),
        company=Company(name=name, website=website, aliases=aliases),
        active=active,
    )
