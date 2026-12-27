"""Strict request models mirroring ``contracts/openapi.yaml`` (ADR-0004 §8).

* ``strict=True``: no coercion (``2.0``, ``"2"`` and ``true`` are not integers; a JSON number
  is not a decimal string).
* ``extra="forbid"``: unknown fields are rejected.
* ``null`` is never accepted, including on optional fields (calculation-spec §5.4).
* Decimal strings must fully match the contract pattern (``numbers.DECIMAL_PATTERN``).
* Currency codes must be in the injected supported table (passed as validation context).

These models cover validation phase 1 only. Phases 2–3 live in ``api/validation.py``.
"""

from __future__ import annotations

import re
from datetime import date, datetime
from typing import Annotated, Final, Literal

from pydantic import AfterValidator, BaseModel, BeforeValidator, ConfigDict, ValidationInfo
from pydantic_core import PydanticCustomError

from carpool_eval.domain.currency_table import CurrencyTable
from carpool_eval.domain.numbers import is_decimal_string

CURRENCIES_CONTEXT_KEY: Final = "currencies"

_DATE_PATTERN: Final = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
# RFC 3339 date-time (contract ``format: date-time``) in the exact forms of spec 5.4 (Q-52, Q-57):
# hours 00-23, minutes and seconds 00-59 (no leap second), offsets up to 23:59.
_DATE_TIME_PATTERN: Final = re.compile(
    r"[0-9]{4}-[0-9]{2}-[0-9]{2}[Tt](?:[01][0-9]|2[0-3]):[0-5][0-9]:[0-5][0-9](?:\.[0-9]+)?"
    r"(?:[Zz]|[+-](?:[01][0-9]|2[0-3]):[0-5][0-9])"
)
_PROVIDER_ID_PATTERN: Final = re.compile(r"[a-z0-9_.-]{1,64}")


def _reject_null(value: object) -> object:
    if value is None:
        raise PydanticCustomError("invalid_type", "null is not accepted; omit the field instead")
    return value


def _check_decimal(value: str) -> str:
    if not is_decimal_string(value):
        raise PydanticCustomError("invalid_decimal", "not a contract decimal string")
    return value


def _check_currency(value: str, info: ValidationInfo) -> str:
    context = info.context
    table = context.get(CURRENCIES_CONTEXT_KEY) if isinstance(context, dict) else None
    if not isinstance(table, CurrencyTable):
        raise TypeError("validation context must provide the currency table")
    if value not in table:
        raise PydanticCustomError("unknown_currency", "currency is not supported")
    return value


def _check_date(value: str) -> str:
    if _DATE_PATTERN.fullmatch(value) is None:
        raise PydanticCustomError("invalid_type", "not an RFC 3339 full-date")
    try:
        date.fromisoformat(value)
    except ValueError:
        raise PydanticCustomError("invalid_type", "not a valid calendar date") from None
    return value


def _check_date_time(value: str) -> str:
    if _DATE_TIME_PATTERN.fullmatch(value) is None:
        raise PydanticCustomError("invalid_type", "not an RFC 3339 date-time")
    try:
        datetime.fromisoformat(value.upper().replace("Z", "+00:00"))
    except ValueError:
        raise PydanticCustomError("invalid_type", "not a valid date-time") from None
    return value


def _check_provider_id(value: str) -> str:
    if _PROVIDER_ID_PATTERN.fullmatch(value) is None:
        raise PydanticCustomError("invalid_type", "provider_id has an invalid format")
    return value


DecimalString = Annotated[str, AfterValidator(_check_decimal)]
CurrencyCode = Annotated[str, AfterValidator(_check_currency)]
DateString = Annotated[str, AfterValidator(_check_date)]
DateTimeString = Annotated[str, AfterValidator(_check_date_time)]
ProviderId = Annotated[str, AfterValidator(_check_provider_id)]

DistanceUnitValue = Literal["km", "mi"]
ConsumptionUnitValue = Literal[
    "l_per_100km",
    "km_per_l",
    "mpg_us",
    "mpg_imp",
    "kwh_per_100km",
    "wh_per_km",
    "km_per_kwh",
    "mi_per_kwh",
]
EnergyUnitValue = Literal["l", "gal_us", "gal_imp", "kwh"]
EnergyTypeValue = Literal["gasoline", "diesel", "lpg", "electricity"]
ConsumptionBasisValue = Literal["measured", "official_rating", "estimate"]
CostSharingMethodValue = Literal["equal_including_driver", "equal_passengers_only"]
ExpenseKindValue = Literal["toll", "parking", "ferry", "other"]
SourceKindValue = Literal["user_entered", "provider"]
OfficialCycleValue = Literal["wltp", "epa_label"]
SpeedBandValue = Literal["under_30", "30_to_60", "60_to_90", "over_90"]


class StrictModel(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", frozen=True)


class Source(StrictModel):
    """Provenance. The kind-dependent field rules (provider fields required for ``provider``,
    forbidden for ``user_entered``) are checked in ``api/validation.py`` so each error is
    reported at the field's own pointer."""

    kind: SourceKindValue
    provider_id: Annotated[ProviderId | None, BeforeValidator(_reject_null)] = None
    retrieved_at: Annotated[DateTimeString | None, BeforeValidator(_reject_null)] = None


class DistanceInput(StrictModel):
    value: DecimalString
    unit: DistanceUnitValue
    source: Source


class ConsumptionInput(StrictModel):
    value: DecimalString
    unit: ConsumptionUnitValue
    source: Source


class EnergyPriceInput(StrictModel):
    amount: DecimalString
    currency: CurrencyCode
    per_unit: EnergyUnitValue
    observed_on: Annotated[DateString | None, BeforeValidator(_reject_null)] = None
    source: Source


class ExpenseInput(StrictModel):
    kind: ExpenseKindValue
    amount: DecimalString
    currency: CurrencyCode
    source: Source


class OccupancyInput(StrictModel):
    occupant_count: int
    cost_sharing_method: CostSharingMethodValue


class AdvertisedPriceInput(StrictModel):
    amount: DecimalString
    currency: CurrencyCode


class SpeedProfileItem(StrictModel):
    speed_band: SpeedBandValue
    distance_km: DecimalString


class Trip(StrictModel):
    distance: DistanceInput
    # The 4-item limit and repeated bands are checked in ``api/validation.py``.
    speed_profile: Annotated[list[SpeedProfileItem] | None, BeforeValidator(_reject_null)] = None
    has_toll: Annotated[bool | None, BeforeValidator(_reject_null)] = None


class RatingPhases(StrictModel):
    low: DecimalString
    medium: DecimalString
    high: DecimalString
    extra_high: DecimalString


class OfficialRating(StrictModel):
    cycle: OfficialCycleValue
    phases: Annotated[RatingPhases | None, BeforeValidator(_reject_null)] = None


class Vehicle(StrictModel):
    energy_type: EnergyTypeValue
    consumption: ConsumptionInput
    consumption_basis: ConsumptionBasisValue
    official_rating: Annotated[OfficialRating | None, BeforeValidator(_reject_null)] = None


class EvaluationRequest(StrictModel):
    trip: Trip
    vehicle: Vehicle
    energy_price: EnergyPriceInput
    # The 10-item limit (L8) is checked before model validation so that, as §5.4 requires,
    # items are not validated once ``too_many_items`` fires.
    additional_expenses: Annotated[list[ExpenseInput], BeforeValidator(_reject_null)] = []
    occupancy: OccupancyInput
    advertised_price: Annotated[AdvertisedPriceInput | None, BeforeValidator(_reject_null)] = None
