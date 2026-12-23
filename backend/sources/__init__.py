"""The registry of sources. To add one, write its module and list it here."""

from sources.alleywatch import AlleyWatch
from sources.antler import Antler
from sources.base import Source
from sources.eu_startups import EUStartups
from sources.speedrun import Speedrun
from sources.yc import YCombinator

SOURCES: dict[str, Source] = {
    source.name: source
    for source in (YCombinator(), Speedrun(), Antler(), EUStartups(), AlleyWatch())
}
