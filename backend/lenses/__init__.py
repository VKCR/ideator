"""The registry of lenses. To add one, write its module and list it here."""

from typing import Any

from lenses.base import Lens
from lenses.geographic_arbitrage import GeographicArbitrage

LENSES: dict[str, Lens[Any]] = {lens.name: lens for lens in (GeographicArbitrage(),)}
