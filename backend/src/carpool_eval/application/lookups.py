"""The configured lookup sources. A provider set to ``None`` is disabled by configuration."""

from __future__ import annotations

from dataclasses import dataclass

from carpool_eval.ports.providers import (
    EnergyPriceCatalog,
    PlaceSearchProvider,
    RouteProvider,
    VehicleCatalog,
)


@dataclass(frozen=True, slots=True)
class LookupService:
    places: PlaceSearchProvider | None
    routes: RouteProvider | None
    vehicles: VehicleCatalog
    prices: EnergyPriceCatalog
