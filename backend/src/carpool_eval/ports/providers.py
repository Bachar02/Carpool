"""Provider interfaces for M2 (M1 plan §8). Typed stubs only: no implementations exist.

They fix the boundary before any provider work starts:

* Adapters (``carpool_eval.adapters``, Agent 4) implement these protocols and translate
  provider formats into these types. Provider-specific shapes never cross this boundary.
* Lookups are separate M2 endpoints. ``POST /v1/evaluations`` never calls a port (ADR-0001);
  the client copies a looked-up value into the evaluation request with ``source.kind = provider``.
* A lookup can fail or be unavailable for a region. Every method returns a ``LookupFailure``
  instead of raising for expected failures, so the caller can offer the manual fallback.
* Values carry explicit units and currencies, and provenance (``provider_id``, ``retrieved_at``).

Field-level details (for example route options, vehicle identifiers) are specified with the M2
contract revision after Agent 4's provider research; these types may grow then.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from enum import StrEnum
from fractions import Fraction
from typing import Protocol

from carpool_eval.domain.limits import ConsumptionBasis
from carpool_eval.domain.units import ConsumptionUnit, DistanceUnit, EnergyType, EnergyUnit


class LookupFailureReason(StrEnum):
    NOT_FOUND = "not_found"
    UNSUPPORTED_REGION = "unsupported_region"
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
class RouteQuery:
    """Place names or coordinates as typed by the user. Never logged or persisted (ADR-0005)."""

    origin: str
    destination: str


@dataclass(frozen=True, slots=True)
class RouteDistance:
    value: Fraction
    unit: DistanceUnit
    provenance: Provenance


@dataclass(frozen=True, slots=True)
class VehicleQuery:
    market: str  # ISO 3166-1 alpha-2 country code of the vehicle market
    make: str
    model: str
    model_year: int | None


@dataclass(frozen=True, slots=True)
class VehicleConsumption:
    energy_type: EnergyType
    value: Fraction
    unit: ConsumptionUnit
    basis: ConsumptionBasis
    provenance: Provenance


@dataclass(frozen=True, slots=True)
class EnergyPriceQuery:
    country: str  # ISO 3166-1 alpha-2
    energy_type: EnergyType


@dataclass(frozen=True, slots=True)
class EnergyPrice:
    amount: Fraction
    currency: str
    per_unit: EnergyUnit
    observed_on: date
    provenance: Provenance


class RouteDistanceProvider(Protocol):
    async def route_distance(self, query: RouteQuery) -> RouteDistance | LookupFailure: ...


class VehicleConsumptionProvider(Protocol):
    async def vehicle_consumption(
        self, query: VehicleQuery
    ) -> tuple[VehicleConsumption, ...] | LookupFailure: ...


class EnergyPriceProvider(Protocol):
    async def energy_price(self, query: EnergyPriceQuery) -> EnergyPrice | LookupFailure: ...
