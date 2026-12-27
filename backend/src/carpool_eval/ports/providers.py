"""Provider interfaces for the lookups of ``contracts/lookups.openapi.yaml`` (ADR-0010).

* Adapters (``carpool_eval.adapters``) implement these protocols and translate provider
  formats into these types. Provider-specific shapes never cross this boundary.
* ``POST /v1/evaluations`` never calls a port (ADR-0001); the client copies a looked-up value
  into the evaluation request with ``source.kind = provider``.
* Expected failures are returned as ``LookupFailure``, never raised, so the caller can offer
  the manual fallback.
* Physical and monetary values are decimal strings with explicit units and currencies.
  ``geometry`` is the only floating-point data: it is for drawing and enters no calculation.
* Place names and coordinates are never logged or persisted (ADR-0005, ADR-0010).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, datetime
from enum import StrEnum
from typing import Protocol

from carpool_eval.domain.prediction import Powertrain
from carpool_eval.domain.real_world import OfficialCycle, RatingPhase, SpeedBand
from carpool_eval.domain.units import ConsumptionUnit, EnergyType, EnergyUnit


class LookupFailureReason(StrEnum):
    NOT_FOUND = "not_found"
    TIMEOUT = "timeout"
    RATE_LIMITED = "rate_limited"
    UNAVAILABLE = "unavailable"
    BAD_RESPONSE = "bad_response"


@dataclass(frozen=True, slots=True)
class LookupFailure:
    reason: LookupFailureReason


@dataclass(frozen=True, slots=True)
class Provenance:
    provider_id: str
    retrieved_at: datetime  # aware UTC


@dataclass(frozen=True, slots=True)
class Attribution:
    text: str
    url: str


# ---------------------------------------------------------------- places


class SearchLanguage(StrEnum):
    DEFAULT = "default"
    EN = "en"
    FR = "fr"
    DE = "de"


@dataclass(frozen=True, slots=True)
class Coordinate:
    """WGS 84 degrees as decimal strings (at most 7 decimals)."""

    lat: str
    lon: str


@dataclass(frozen=True, slots=True)
class Place:
    label: str
    location: Coordinate
    context: str | None = None
    country_code: str | None = None


@dataclass(frozen=True, slots=True)
class PlaceResults:
    places: tuple[Place, ...]
    attribution: Attribution


class PlaceSearchProvider(Protocol):
    async def search(
        self, query: str, language: SearchLanguage, near: Coordinate | None = None
    ) -> PlaceResults | LookupFailure:
        """``near`` biases the ranking towards a point; results elsewhere are still returned."""
        ...


# ---------------------------------------------------------------- routes


class RouteVariant(StrEnum):
    RECOMMENDED = "recommended"
    ALTERNATIVE = "alternative"
    AVOID_MOTORWAYS_TOLLS = "avoid_motorways_tolls"


class RoadCategory(StrEnum):
    MOTORWAY = "motorway"
    MAJOR = "major"
    LOCAL = "local"
    OTHER = "other"


@dataclass(frozen=True, slots=True)
class RoadShare:
    category: RoadCategory
    distance_km: str
    share_percent: str


@dataclass(frozen=True, slots=True)
class SpeedShare:
    speed_band: SpeedBand
    distance_km: str
    share_percent: str


@dataclass(frozen=True, slots=True)
class Elevation:
    ascent_m: str
    descent_m: str


@dataclass(frozen=True, slots=True)
class Route:
    variant: RouteVariant
    distance_km: str  # at most 3 decimals
    duration_seconds: int  # modelled, without live traffic
    geometry: tuple[tuple[float, float], ...]  # (longitude, latitude), simplified
    road_breakdown: tuple[RoadShare, ...] | None = None
    elevation: Elevation | None = None
    has_toll: bool | None = None
    has_ferry: bool | None = None
    speed_profile: tuple[SpeedShare, ...] | None = None


@dataclass(frozen=True, slots=True)
class RouteResults:
    routes: tuple[Route, ...]  # one to three; the first is the default
    provenance: Provenance
    attribution: Attribution


class RouteProvider(Protocol):
    async def find_routes(
        self, origin: Coordinate, destination: Coordinate
    ) -> RouteResults | LookupFailure: ...


# ---------------------------------------------------------------- reference snapshots


@dataclass(frozen=True, slots=True)
class Market:
    id: str
    dataset_name: str
    dataset_url: str
    retrieved_on: date


@dataclass(frozen=True, slots=True)
class RatedConsumption:
    """A combined official rating, in the unit the snapshot gives."""

    value: str
    unit: ConsumptionUnit
    cycle: OfficialCycle | None = None
    phases: Mapping[RatingPhase, str] | None = None
    """WLTP consumption per speed phase, in the same unit."""


@dataclass(frozen=True, slots=True)
class VehicleVariant:
    id: str
    label: str
    powertrain: Powertrain
    provenance: Provenance
    model_year: int | None = None
    energy_type: EnergyType | None = None
    consumption: RatedConsumption | None = None


@dataclass(frozen=True, slots=True)
class VehicleMatch:
    make: str
    model: str


class VehicleCatalog(Protocol):
    """Local snapshot: lookups cannot fail; unknown names give an empty result."""

    def markets(self) -> tuple[Market, ...]: ...

    def makes(self, market: str) -> tuple[str, ...]: ...

    def models(self, market: str, make: str) -> tuple[str, ...]: ...

    def variants(self, market: str, make: str, model: str) -> tuple[VehicleVariant, ...]: ...

    def search(self, market: str, query: str) -> tuple[VehicleMatch, ...]:
        """At most 20 make/model pairs containing every word of ``query``, ignoring case and
        accents. Pairs whose make starts with the first word come first, then alphabetical."""
        ...


class PriceKind(StrEnum):
    NATIONAL_AVERAGE = "national_average"
    REGULATED = "regulated"


@dataclass(frozen=True, slots=True)
class PriceReference:
    amount: str
    currency: str
    per_unit: EnergyUnit
    observed_on: date
    kind: PriceKind
    source_name: str
    source_url: str
    provenance: Provenance
    grade: str | None = None


class EnergyPriceCatalog(Protocol):
    def prices(self, country: str, energy_type: EnergyType) -> tuple[PriceReference, ...]:
        """In the snapshot's order (recommended grade first); empty when not covered."""
        ...
