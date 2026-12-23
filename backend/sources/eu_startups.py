"""Funding rounds of European startups, from the news site EU-Startups."""

import re
from typing import ClassVar

from config import get_config
from sources.feeds import NewsFeed


class EUStartups(NewsFeed):
    name = "eu_startups"
    label = "EU-Startups"
    description = "News articles about the latest funding rounds in Europe."
    # The address is spelled this way.
    url: ClassVar[str] = "https://www.eu-startups.com/category/fundin/feed/"
    round_ups: ClassVar[re.Pattern[str]] = re.compile(r"\bfunding round-?ups?\b", re.IGNORECASE)

    @property
    def days(self) -> int:
        return get_config().sources.eu_startups.days
