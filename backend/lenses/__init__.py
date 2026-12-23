"""The registry of lenses. To add one, write its module and list it here."""

from typing import Any

from lenses.base import Lens
from lenses.bundle import UnbundleRebundle
from lenses.enabler_swap import EnablerSwap
from lenses.geographic_arbitrage import GeographicArbitrage
from lenses.trend_cluster import TrendCluster
from lenses.vertical_swap import VerticalSwap

LENSES: dict[str, Lens[Any]] = {
    lens.name: lens
    for lens in (
        GeographicArbitrage(),
        VerticalSwap(),
        TrendCluster(),
        EnablerSwap(),
        UnbundleRebundle(),
    )
}
