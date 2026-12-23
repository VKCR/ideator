"""Funding rounds of American startups, mostly from New York, from the news site AlleyWatch."""

import re
from typing import ClassVar

from config import get_config
from sources.feeds import NewsFeed


class AlleyWatch(NewsFeed):
    name = "alleywatch"
    label = "AlleyWatch"
    description = "Interviews of founders who have just raised funds, mostly in New York."
    url: ClassVar[str] = "https://www.alleywatch.com/category/funding/feed/"
    round_ups: ClassVar[re.Pattern[str]] = re.compile(
        r"\bfunding report\b|^the \d+ largest\b.*\brounds\b|\bweek in review\b", re.IGNORECASE
    )

    @property
    def days(self) -> int:
        return get_config().sources.alleywatch.days
