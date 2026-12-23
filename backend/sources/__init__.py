"""The registry of sources. To add one, write its module and list it here."""

from sources.base import Source
from sources.yc import YCombinator

SOURCES: dict[str, Source] = {source.name: source for source in (YCombinator(),)}
