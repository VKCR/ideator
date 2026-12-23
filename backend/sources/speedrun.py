"""The companies of speedrun, the accelerator of the investor a16z."""

import json
import re
from collections.abc import Iterator
from typing import Any

import httpx
from pydantic import BaseModel, Field

from config import get_config
from sources.base import Company, ScrapedItem

COMPANIES = "https://speedrun.a16z.com/companies"
# What the page was built from.
PAGE_DATA = re.compile(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', re.DOTALL)
COHORT = re.compile(r"SR\d+")


class _Listed(BaseModel):
    slug: str


class _List(BaseModel):
    companies: list[_Listed]


class _Options(BaseModel):
    cohorts: list[str]


class _Filters(BaseModel):
    cohorts: list[str]


class _ListPage(BaseModel):
    list: _List
    filters: _Filters
    options: _Options


class _Company(BaseModel):
    """The fields to keep. The team size is left out, since it changes without saying much."""

    name: str
    website: str | None = Field(default=None, validation_alias="websiteUrl")
    one_liner: str | None = Field(default=None, validation_alias="oneLiner")
    description: list[str] = []
    industries: list[str] = []
    location: str | None = None
    cohort: str | None = None
    founded_year: int | None = Field(default=None, validation_alias="foundedYear")


class _CompanyPage(BaseModel):
    company: _Company


class Speedrun:
    name = "speedrun"
    label = "a16z speedrun"
    description = "Companies from the most recent cohorts of a16z's accelerator."

    def fetch(self, client: httpx.Client) -> Iterator[ScrapedItem]:
        # The page shows the latest cohort unless told otherwise.
        options = _ListPage.model_validate(_page_data(client.get(COMPANIES))).options
        cohorts = sorted(filter(COHORT.fullmatch, options.cohorts), reverse=True)
        if not cohorts:
            raise ValueError("No cohort found: the page's format may have changed")
        for cohort in cohorts[: get_config().sources.speedrun.cohorts]:
            response = client.get(COMPANIES, params={"cohort": cohort})
            page = _ListPage.model_validate(_page_data(response))
            # The site ignores what it doesn't understand, and then shows the latest cohort.
            if page.filters.cohorts != [cohort] or not page.list.companies:
                raise ValueError(f"Cohort {cohort} not found: the page's format may have changed")
            for listed in page.list.companies:
                url = f"{COMPANIES}/{listed.slug}"
                response = client.get(url)
                # Removed since the list was made.
                if response.status_code == 404:
                    continue
                yield _to_item(url, _CompanyPage.model_validate(_page_data(response)).company)


def _page_data(response: httpx.Response) -> Any:
    found = PAGE_DATA.search(response.raise_for_status().text)
    if not found:
        raise ValueError(f"No data found on {response.url}: its format may have changed")
    return json.loads(found[1])["props"]["pageProps"]


def _to_item(url: str, company: _Company) -> ScrapedItem:
    content = company.model_dump() | {"accelerator": "a16z speedrun"}
    return ScrapedItem(
        url=url,
        content=json.dumps(content, ensure_ascii=False, indent=2),
        company=Company(name=company.name, website=company.website),
    )
