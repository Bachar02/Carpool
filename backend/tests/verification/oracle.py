"""Independent calculation oracle for methodology 1.1.0 (Agent 5).

Written from ``docs/domain/calculation-spec.md`` alone, as a separate implementation of the
specification. It MUST NOT import ``carpool_eval`` (testing doc §2): its value is that it
shares no code with the domain it checks.

Numeric model (spec §3): every value is an exact ``fractions.Fraction``; there is no binary
floating point and no ``Decimal`` anywhere. Output strings are produced with integer
arithmetic only (``format_fixed``).

Entry points:

* ``evaluate`` validates a request (spec §5.4, three phases) and returns the full
  ``EvaluationResult`` body plus the exact figures behind it, or raises
  ``OracleValidationError`` with the expected ``{(pointer, code)}`` set.
* ``build_reference_data`` returns the ``GET /v1/reference`` body (spec §5.6).

The evaluation timestamp and the supported-currency table (code -> minor units) are injected
by the caller, exactly as the application does for the domain (spec §5.5, §11.1).
"""

from __future__ import annotations

import datetime as dt
import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from fractions import Fraction
from typing import Any, Final

type JsonObject = dict[str, Any]

CONTRACT_VERSION: Final = "1.1.0"
METHODOLOGY_VERSION: Final = "1.1.0"

# --------------------------------------------------------------------------- constants (§4)
MILE_KM: Final = Fraction(1_609_344, 1_000_000)
US_GALLON_L: Final = Fraction(3_785_411_784, 1_000_000_000)
IMPERIAL_GALLON_L: Final = Fraction(454_609, 100_000)

LIQUID_ENERGY_TYPES: Final = ("gasoline", "diesel", "lpg")
ENERGY_TYPES: Final = (*LIQUID_ENERGY_TYPES, "electricity")
LIQUID_CONSUMPTION_UNITS: Final = ("l_per_100km", "km_per_l", "mpg_us", "mpg_imp")
ELECTRIC_CONSUMPTION_UNITS: Final = ("kwh_per_100km", "wh_per_km", "km_per_kwh", "mi_per_kwh")
CONSUMPTION_UNITS: Final = (*LIQUID_CONSUMPTION_UNITS, *ELECTRIC_CONSUMPTION_UNITS)
LIQUID_PRICE_UNITS: Final = ("l", "gal_us", "gal_imp")
ELECTRIC_PRICE_UNITS: Final = ("kwh",)
PRICE_UNITS: Final = (*LIQUID_PRICE_UNITS, *ELECTRIC_PRICE_UNITS)
DISTANCE_UNITS: Final = ("km", "mi")
CONSUMPTION_BASES: Final = ("measured", "official_rating", "estimate")
COST_SHARING_METHODS: Final = ("equal_including_driver", "equal_passengers_only")
EXPENSE_KINDS: Final = ("toll", "parking", "ferry", "other")
SOURCE_KINDS: Final = ("user_entered", "provider")

# Energy-unit size of one price unit, in canonical units (§4.3).
CANONICAL_UNITS_PER_PRICE_UNIT: Final[Mapping[str, Fraction]] = {
    "l": Fraction(1),
    "gal_us": US_GALLON_L,
    "gal_imp": IMPERIAL_GALLON_L,
    "kwh": Fraction(1),
}


@dataclass(frozen=True)
class Band:
    """Consumption-uncertainty band and base confidence for one basis (§5.3)."""

    lower_pct: int
    upper_pct: int
    base_confidence: str


BANDS: Final[Mapping[str, Band]] = {
    "measured": Band(10, 10, "high"),
    "official_rating": Band(10, 20, "medium"),
    "estimate": Band(20, 20, "low"),
}
CONFIDENCE_RANK: Final[Mapping[str, int]] = {"low": 0, "medium": 1, "high": 2}

# --------------------------------------------------------------------------- official ratings (§5.8)
CYCLES: Final = ("wltp", "epa_label")
SPEED_BANDS: Final = ("under_30", "30_to_60", "60_to_90", "over_90")
PHASES: Final = ("low", "medium", "high", "extra_high")  # same order as SPEED_BANDS
WLTP_GAP_TENTHS: Final[Mapping[str, int]] = {"gasoline": 204, "diesel": 167, "electricity": 220}
CORRECTED_BAND: Final = Band(15, 15, "medium")
PROFILE_TOLERANCE_PERCENT: Final = 5
SCALE_END_PERCENT: Final = 125  # the axis ends 25 % after the largest value (§10.4)

# --------------------------------------------------------------------------- limits (§5.6)
MAX_DISTANCE_KM: Final = Fraction(20_000)  # L1, 0 < d
LIQUID_HARD_RANGE: Final = (Fraction(1, 2), Fraction(100))  # L2, L/100 km
LIQUID_TYPICAL_RANGE: Final = (Fraction(2), Fraction(25))  # L3
ELECTRIC_HARD_RANGE: Final = (Fraction(1), Fraction(200))  # L4, kWh/100 km
ELECTRIC_TYPICAL_RANGE: Final = (Fraction(8), Fraction(40))  # L5
MAX_ENERGY_PRICE: Final = Fraction(10_000_000)  # L6
MAX_EXPENSE_AMOUNT: Final = Fraction(1_000_000_000)  # L7
MAX_EXPENSES: Final = 10  # L8
MAX_ADVERTISED_PRICE: Final = Fraction(1_000_000_000)  # L9
OCCUPANT_COUNT_MIN: Final = 2  # L10, including the driver
OCCUPANT_COUNT_MAX: Final = 8
STALE_AFTER_DAYS: Final = 31  # L11, stale iff age_days > 31
FUTURE_TOLERANCE_DAYS: Final = 1  # L12
DEFAULT_COST_SHARING_METHOD: Final = "equal_including_driver"

# Patterns are applied with ``fullmatch`` and ASCII digits only (spec §3.5).
DECIMAL_INPUT: Final = re.compile(r"(0|[1-9][0-9]{0,11})(\.[0-9]{1,6})?")
DATE_INPUT: Final = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
PROVIDER_ID: Final = re.compile(r"[a-z0-9_.-]{1,64}")
RFC3339_DATE_TIME: Final = re.compile(
    r"([0-9]{4}-[0-9]{2}-[0-9]{2})[Tt]([0-9]{2}):([0-9]{2}):([0-9]{2})(\.[0-9]+)?"
    r"([Zz]|[+-]([0-9]{2}):([0-9]{2}))"
)


def is_rfc3339_date_time(value: object) -> bool:
    """``retrieved_at`` as accepted by spec §5.4 (M1 clarification, review Q-52).

    Exactly ``YYYY-MM-DDTHH:MM:SS[.fraction](Z|+hh:mm|-hh:mm)``, ``T``/``Z`` in either case,
    a real calendar date, hours 00-23, minutes 00-59 and seconds 00-59 (no leap second).
    """
    if not isinstance(value, str):
        return False
    match = RFC3339_DATE_TIME.fullmatch(value)
    if match is None:
        return False
    date_text, hour, minute, second, _, _, offset_hour, offset_minute = match.groups()
    try:
        dt.date.fromisoformat(date_text)
    except ValueError:
        return False
    if int(hour) > 23 or int(minute) > 59 or int(second) > 59:
        return False
    return offset_hour is None or (int(offset_hour) <= 23 and int(offset_minute) <= 59)


def is_liquid(energy_type: str) -> bool:
    return energy_type in LIQUID_ENERGY_TYPES


def hard_range(energy_type: str) -> tuple[Fraction, Fraction]:
    return LIQUID_HARD_RANGE if is_liquid(energy_type) else ELECTRIC_HARD_RANGE


def typical_range(energy_type: str) -> tuple[Fraction, Fraction]:
    return LIQUID_TYPICAL_RANGE if is_liquid(energy_type) else ELECTRIC_TYPICAL_RANGE


def divisor_for(occupant_count: int, method: str) -> int:
    """Cost-sharing divisor (§7); ``occupant_count`` includes the driver."""
    if method == "equal_including_driver":
        return occupant_count
    if method == "equal_passengers_only":
        return occupant_count - 1
    raise ValueError(f"unknown cost-sharing method {method!r}")


# --------------------------------------------------------------------------- conversions (§4)
def distance_to_km(value: Fraction, unit: str) -> Fraction:
    if unit == "km":
        return value
    if unit == "mi":
        return value * MILE_KM
    raise ValueError(f"unknown distance unit {unit!r}")


def _mpg_form(gallon_l: Fraction) -> Callable[[Fraction], Fraction]:
    return lambda value: (100 * gallon_l) / (MILE_KM * value)


# The §4.2 table. Inverse units are self-inverse ("same form"), so one map serves both ways.
_TO_CANONICAL: Final[Mapping[str, Callable[[Fraction], Fraction]]] = {
    "l_per_100km": lambda value: value,
    "km_per_l": lambda value: 100 / value,
    "mpg_us": _mpg_form(US_GALLON_L),
    "mpg_imp": _mpg_form(IMPERIAL_GALLON_L),
    "kwh_per_100km": lambda value: value,
    "wh_per_km": lambda value: value / 10,
    "km_per_kwh": lambda value: 100 / value,
    "mi_per_kwh": lambda value: 100 / (MILE_KM * value),
}
_FROM_CANONICAL: Final[Mapping[str, Callable[[Fraction], Fraction]]] = {
    **_TO_CANONICAL,
    "wh_per_km": lambda canonical: canonical * 10,
}


def consumption_to_canonical(value: Fraction, unit: str) -> Fraction:
    """Input consumption -> L/100 km or kWh/100 km. ``value`` must be > 0 for inverse units."""
    return _TO_CANONICAL[unit](value)


def consumption_from_canonical(canonical: Fraction, unit: str) -> Fraction:
    """Canonical consumption -> input unit (§4.2 inverse column)."""
    return _FROM_CANONICAL[unit](canonical)


def price_to_canonical(amount: Fraction, per_unit: str) -> Fraction:
    """Price per price unit -> price per L or kWh (§4.3)."""
    return amount / CANONICAL_UNITS_PER_PRICE_UNIT[per_unit]


# --------------------------------------------------------------------------- formatting (§3, §9)
def floor_fraction(value: Fraction) -> int:
    return value.numerator // value.denominator


def ceil_fraction(value: Fraction) -> int:
    return -((-value.numerator) // value.denominator)


def _digits_with_point(magnitude: int, places: int) -> str:
    digits = str(magnitude)
    if places == 0:
        return digits
    digits = digits.rjust(places + 1, "0")
    return f"{digits[:-places]}.{digits[-places:]}"


def format_fixed(value: Fraction, places: int) -> str:
    """Round half away from zero to ``places`` decimals; plain notation; never ``-0``."""
    scaled = abs(value) * 10**places
    magnitude = floor_fraction(scaled)
    if scaled - magnitude >= Fraction(1, 2):
        magnitude += 1
    sign = "-" if value < 0 and magnitude != 0 else ""
    return sign + _digits_with_point(magnitude, places)


def format_exact(value: Fraction, places: int) -> str:
    """Format a value that is already a multiple of ``10**-places`` (no rounding allowed)."""
    scaled = value * 10**places
    if scaled.denominator != 1 or value < 0:
        raise ValueError(f"{value} is not a non-negative multiple of 10**-{places}")
    return _digits_with_point(scaled.numerator, places)


def format_inward(value: Fraction, *, round_up: bool, places: int = 2) -> str:
    """Directed rounding for displayed bounds (§5.2): minimum up, maximum down."""
    scaled = value * 10**places
    magnitude = ceil_fraction(scaled) if round_up else floor_fraction(scaled)
    return format_exact(Fraction(magnitude, 10**places), places)


def parse_decimal(text: str) -> Fraction:
    """Exact value of a string that already fully matches ``DECIMAL_INPUT``."""
    whole, _, fraction_digits = text.partition(".")
    return Fraction(int(whole + fraction_digits), 10 ** len(fraction_digits))


def significant_places(text: str) -> int:
    """Decimal places ignoring trailing zeros (§5.1): ``"1000.00"`` -> 0."""
    _, _, fraction_digits = text.partition(".")
    return len(fraction_digits.rstrip("0"))


def decade_exponent(value: Fraction) -> int:
    """The integer ``e`` with ``10**e <= value < 10**(e + 1)``, for ``value > 0``. Never a log."""
    if value <= 0:
        raise ValueError("decade_exponent needs a positive value")
    exponent = 0
    while Fraction(10) ** exponent > value:
        exponent -= 1
    while Fraction(10) ** (exponent + 1) <= value:
        exponent += 1
    return exponent


@dataclass(frozen=True)
class ExactRange:
    low: Fraction
    point: Fraction
    high: Fraction


@dataclass(frozen=True)
class PresentedValues:
    """A presented range as exact values (§9.2); ``places`` is the formatted decimal count."""

    low: Fraction
    point: Fraction
    high: Fraction
    step: Fraction
    places: int

    def as_json(self, currency: str) -> JsonObject:
        return {
            "low": format_exact(self.low, self.places),
            "point": format_exact(self.point, self.places),
            "high": format_exact(self.high, self.places),
            "step": format_exact(self.step, self.places),
            "currency": currency,
        }


def present(exact: ExactRange, minor_units: int) -> PresentedValues:
    """Presentation rounding of §9.2."""
    if exact.high == 0:
        step_exponent = -minor_units
    else:
        step_exponent = max(decade_exponent(exact.high) - 1, -minor_units)
    step = Fraction(10) ** step_exponent
    return PresentedValues(
        low=floor_fraction(exact.low / step) * step,
        point=floor_fraction(exact.point / step + Fraction(1, 2)) * step,
        high=ceil_fraction(exact.high / step) * step,
        step=step,
        places=max(0, -step_exponent),
    )


def format_evaluated_at(evaluated_at: dt.datetime) -> str:
    """RFC 3339 UTC, whole seconds, ``Z`` suffix (§11.1)."""
    utc = evaluated_at.astimezone(dt.UTC)
    return (
        f"{utc.year:04d}-{utc.month:02d}-{utc.day:02d}"
        f"T{utc.hour:02d}:{utc.minute:02d}:{utc.second:02d}Z"
    )


# --------------------------------------------------------------------------- errors
class OracleValidationError(Exception):
    """The request is rejected with HTTP 422; ``errors`` is the expected {(pointer, code)} set."""

    def __init__(self, errors: Mapping[str, str]) -> None:
        self.errors: frozenset[tuple[str, str]] = frozenset(errors.items())
        super().__init__(sorted(self.errors))


class OracleMalformedRequestError(Exception):
    """The body is not a JSON object: HTTP 400 ``malformed_request`` (contract), not a 422."""


# --------------------------------------------------------------------------- validation (§5)
def json_pointer(*parts: str | int) -> str:
    """RFC 6901 pointer from unescaped reference tokens."""
    return "".join("/" + str(part).replace("~", "~0").replace("/", "~1") for part in parts)


def _is_json_integer(value: object) -> bool:
    # Strict mode (§5): only integer tokens. bool is an int subclass in Python; JSON 3.0 is not int.
    return type(value) is int


@dataclass(frozen=True)
class ParsedExpense:
    kind: str
    amount: Fraction
    currency: str


@dataclass(frozen=True)
class ParsedRequest:
    """A request that passed all three validation phases, as exact values."""

    distance: Fraction
    distance_unit: str
    energy_type: str
    consumption: Fraction
    consumption_unit: str
    consumption_basis: str
    price: Fraction
    price_currency: str
    price_unit: str
    observed_on: dt.date | None
    expenses: tuple[ParsedExpense, ...]
    occupant_count: int
    method: str
    advertised: Fraction | None
    advertised_currency: str | None
    cycle: str | None = None
    phases: tuple[Fraction, ...] | None = None  # in PHASES order, in the consumption unit
    profile: Mapping[str, Fraction] | None = None  # km per speed band
    has_toll: bool | None = None


@dataclass
class _ExpenseDraft:
    kind: str | None = None
    amount: Fraction | None = None
    amount_text: str | None = None
    currency: str | None = None


@dataclass
class _Draft:
    """Values that passed phase 1 (``None`` = missing or failed)."""

    distance: Fraction | None = None
    distance_unit: str | None = None
    energy_type: str | None = None
    consumption: Fraction | None = None
    consumption_unit: str | None = None
    consumption_basis: str | None = None
    price: Fraction | None = None
    price_currency: str | None = None
    price_unit: str | None = None
    observed_on: dt.date | None = None
    has_observed_on: bool = False
    expenses: list[_ExpenseDraft] | None = None
    occupant_count: int | None = None
    method: str | None = None
    has_advertised: bool = False
    advertised: Fraction | None = None
    advertised_text: str | None = None
    advertised_currency: str | None = None
    cycle: str | None = None
    has_phases: bool = False
    phases: dict[str, Fraction] | None = None
    has_profile: bool = False
    profile: dict[str, Fraction] | None = None
    has_toll: bool | None = None


_ROOT_KEYS: Final = (
    "trip",
    "vehicle",
    "energy_price",
    "additional_expenses",
    "occupancy",
    "advertised_price",
)
_ROOT_REQUIRED: Final = ("trip", "vehicle", "energy_price", "occupancy")
_SOURCE_KEYS: Final = ("kind", "provider_id", "retrieved_at")
_PROVIDER_FIELDS: Final = ("provider_id", "retrieved_at")


class _Validator:
    """Three-phase validation of §5.4. One error per pointer: the first failing rule wins."""

    def __init__(self, minor_units: Mapping[str, int], evaluation_date: dt.date) -> None:
        self._minor_units = minor_units
        self._evaluation_date = evaluation_date
        self._errors: dict[str, str] = {}

    def _add(self, pointer: str, code: str) -> None:
        self._errors.setdefault(pointer, code)

    # ---------------- phase 1 helpers: return the accepted value or None
    def _object(
        self,
        value: object,
        path: tuple[str | int, ...],
        allowed: tuple[str, ...],
        required: tuple[str, ...],
    ) -> dict[str, object] | None:
        if not isinstance(value, dict):
            self._add(json_pointer(*path), "invalid_type")
            return None
        for key in value:
            if key not in allowed:
                self._add(json_pointer(*path, key), "unknown_field")
        for key in required:
            if key not in value:
                self._add(json_pointer(*path, key), "required")
        return value

    def _decimal(self, value: object, path: tuple[str | int, ...]) -> tuple[Fraction, str] | None:
        if not isinstance(value, str):
            self._add(json_pointer(*path), "invalid_type")
            return None
        if DECIMAL_INPUT.fullmatch(value) is None:
            self._add(json_pointer(*path), "invalid_decimal")
            return None
        return parse_decimal(value), value

    def _enum(
        self, value: object, path: tuple[str | int, ...], allowed: tuple[str, ...]
    ) -> str | None:
        if not isinstance(value, str):
            self._add(json_pointer(*path), "invalid_type")
            return None
        if value not in allowed:
            self._add(json_pointer(*path), "unsupported_value")
            return None
        return value

    def _currency(self, value: object, path: tuple[str | int, ...]) -> str | None:
        if not isinstance(value, str):
            self._add(json_pointer(*path), "invalid_type")
            return None
        if value not in self._minor_units:
            self._add(json_pointer(*path), "unknown_currency")
            return None
        return value

    def _source(self, value: object, path: tuple[str | int, ...]) -> None:
        source = self._object(value, path, _SOURCE_KEYS, ("kind",))
        if source is None:
            return
        kind = (
            self._enum(source["kind"], (*path, "kind"), SOURCE_KINDS) if "kind" in source else None
        )
        if kind == "user_entered":
            for name in _PROVIDER_FIELDS:
                if name in source:
                    self._add(json_pointer(*path, name), "unknown_field")  # §5.4
        elif kind == "provider":
            for name in _PROVIDER_FIELDS:
                if name not in source:
                    self._add(json_pointer(*path, name), "required")
        # M1 clarification of §5.4: a provider_id outside the contract pattern or length, or a
        # retrieved_at that is not an RFC 3339 date-time, is invalid_type. This is a per-field
        # phase-1 check: it does not depend on ``kind`` being valid. On a user_entered source
        # the field is unknown_field instead (added above, which wins for that pointer).
        if "provider_id" in source:
            provider_id = source["provider_id"]
            if not isinstance(provider_id, str) or PROVIDER_ID.fullmatch(provider_id) is None:
                self._add(json_pointer(*path, "provider_id"), "invalid_type")
        if "retrieved_at" in source and not is_rfc3339_date_time(source["retrieved_at"]):
            self._add(json_pointer(*path, "retrieved_at"), "invalid_type")

    def _date(self, value: object, path: tuple[str | int, ...]) -> dt.date | None:
        # §5.4: a malformed or impossible calendar date is invalid_type.
        if not isinstance(value, str) or DATE_INPUT.fullmatch(value) is None:
            self._add(json_pointer(*path), "invalid_type")
            return None
        try:
            return dt.date.fromisoformat(value)
        except ValueError:
            self._add(json_pointer(*path), "invalid_type")
            return None

    # ---------------- phase 1: structure, per field
    def _phase1(self, request: dict[str, object]) -> _Draft:
        draft = _Draft()
        self._object(request, (), _ROOT_KEYS, _ROOT_REQUIRED)
        if "trip" in request:
            self._trip(request["trip"], draft)
        if "vehicle" in request:
            self._vehicle(request["vehicle"], draft)
        if "energy_price" in request:
            self._energy_price(request["energy_price"], draft)
        if "additional_expenses" in request:
            self._expenses(request["additional_expenses"], draft)
        else:
            draft.expenses = []  # omitted: echoed as [] (E26)
        if "occupancy" in request:
            self._occupancy(request["occupancy"], draft)
        if "advertised_price" in request:
            draft.has_advertised = True
            self._advertised(request["advertised_price"], draft)
        return draft

    def _trip(self, value: object, draft: _Draft) -> None:
        trip = self._object(
            value, ("trip",), ("distance", "speed_profile", "has_toll"), ("distance",)
        )
        if trip is None:
            return
        if "has_toll" in trip:
            if isinstance(trip["has_toll"], bool):
                draft.has_toll = trip["has_toll"]
            else:
                self._add("/trip/has_toll", "invalid_type")
        if "speed_profile" in trip:
            draft.has_profile = True
            self._speed_profile(trip["speed_profile"], draft)
        if "distance" not in trip:
            return
        path = ("trip", "distance")
        distance = self._object(
            trip["distance"], path, ("value", "unit", "source"), ("value", "unit", "source")
        )
        if distance is None:
            return
        if "value" in distance and (parsed := self._decimal(distance["value"], (*path, "value"))):
            draft.distance = parsed[0]
        if "unit" in distance:
            draft.distance_unit = self._enum(distance["unit"], (*path, "unit"), DISTANCE_UNITS)
        if "source" in distance:
            self._source(distance["source"], (*path, "source"))

    def _speed_profile(self, value: object, draft: _Draft) -> None:
        root = ("trip", "speed_profile")
        if not isinstance(value, list):
            self._add(json_pointer(*root), "invalid_type")
            return
        if len(value) > len(SPEED_BANDS):
            self._add(json_pointer(*root), "too_many_items")  # rows are not validated
            return
        draft.profile = {}
        named: list[object] = []
        for index, row_value in enumerate(value):
            path = (*root, index)
            keys = ("speed_band", "distance_km")
            row = self._object(row_value, path, keys, keys)
            if row is None:
                continue
            band = None
            if "speed_band" in row:
                band = self._enum(row["speed_band"], (*path, "speed_band"), SPEED_BANDS)
                if band in named:  # each band at most once
                    self._add(json_pointer(*path, "speed_band"), "unsupported_value")
                named.append(row["speed_band"])
            if "distance_km" in row:
                km = self._decimal(row["distance_km"], (*path, "distance_km"))
                if km is not None and band is not None:
                    draft.profile[band] = km[0]

    def _official_rating(self, value: object, draft: _Draft) -> None:
        path = ("vehicle", "official_rating")
        rating = self._object(value, path, ("cycle", "phases"), ("cycle",))
        if rating is None:
            return
        if "cycle" in rating:
            draft.cycle = self._enum(rating["cycle"], (*path, "cycle"), CYCLES)
        if "phases" not in rating:
            return
        draft.has_phases = True
        phases = self._object(rating["phases"], (*path, "phases"), PHASES, PHASES)
        if phases is None:
            return
        draft.phases = {}
        for phase in PHASES:
            if phase in phases:
                parsed = self._decimal(phases[phase], (*path, "phases", phase))
                if parsed is not None:
                    draft.phases[phase] = parsed[0]

    def _vehicle(self, value: object, draft: _Draft) -> None:
        keys = ("energy_type", "consumption", "consumption_basis")
        vehicle = self._object(value, ("vehicle",), (*keys, "official_rating"), keys)
        if vehicle is None:
            return
        if "official_rating" in vehicle:
            self._official_rating(vehicle["official_rating"], draft)
        if "energy_type" in vehicle:
            draft.energy_type = self._enum(
                vehicle["energy_type"], ("vehicle", "energy_type"), ENERGY_TYPES
            )
        if "consumption_basis" in vehicle:
            draft.consumption_basis = self._enum(
                vehicle["consumption_basis"], ("vehicle", "consumption_basis"), CONSUMPTION_BASES
            )
        if "consumption" not in vehicle:
            return
        path = ("vehicle", "consumption")
        consumption = self._object(
            vehicle["consumption"], path, ("value", "unit", "source"), ("value", "unit", "source")
        )
        if consumption is None:
            return
        if "value" in consumption and (
            parsed := self._decimal(consumption["value"], (*path, "value"))
        ):
            draft.consumption = parsed[0]
        if "unit" in consumption:
            draft.consumption_unit = self._enum(
                consumption["unit"], (*path, "unit"), CONSUMPTION_UNITS
            )
        if "source" in consumption:
            self._source(consumption["source"], (*path, "source"))

    def _energy_price(self, value: object, draft: _Draft) -> None:
        path = ("energy_price",)
        price = self._object(
            value,
            path,
            ("amount", "currency", "per_unit", "observed_on", "source"),
            ("amount", "currency", "per_unit", "source"),
        )
        if price is None:
            return
        if "amount" in price and (parsed := self._decimal(price["amount"], (*path, "amount"))):
            draft.price = parsed[0]
        if "currency" in price:
            draft.price_currency = self._currency(price["currency"], (*path, "currency"))
        if "per_unit" in price:
            draft.price_unit = self._enum(price["per_unit"], (*path, "per_unit"), PRICE_UNITS)
        if "observed_on" in price:
            draft.has_observed_on = True
            draft.observed_on = self._date(price["observed_on"], (*path, "observed_on"))
        if "source" in price:
            self._source(price["source"], (*path, "source"))

    def _expenses(self, value: object, draft: _Draft) -> None:
        if not isinstance(value, list):
            self._add("/additional_expenses", "invalid_type")
            return
        if len(value) > MAX_EXPENSES:
            self._add("/additional_expenses", "too_many_items")  # items are not validated (§5.4)
            return
        draft.expenses = []
        keys = ("kind", "amount", "currency", "source")
        for index, item_value in enumerate(value):
            path: tuple[str | int, ...] = ("additional_expenses", index)
            item = self._object(item_value, path, keys, keys)
            if item is None:
                continue
            expense = _ExpenseDraft()
            if "kind" in item:
                expense.kind = self._enum(item["kind"], (*path, "kind"), EXPENSE_KINDS)
            if "amount" in item and (parsed := self._decimal(item["amount"], (*path, "amount"))):
                expense.amount, expense.amount_text = parsed
            if "currency" in item:
                expense.currency = self._currency(item["currency"], (*path, "currency"))
            if "source" in item:
                self._source(item["source"], (*path, "source"))
            draft.expenses.append(expense)

    def _occupancy(self, value: object, draft: _Draft) -> None:
        keys = ("occupant_count", "cost_sharing_method")
        occupancy = self._object(value, ("occupancy",), keys, keys)
        if occupancy is None:
            return
        if "occupant_count" in occupancy:
            count = occupancy["occupant_count"]
            if _is_json_integer(count):
                assert isinstance(count, int)
                draft.occupant_count = count
            else:
                self._add("/occupancy/occupant_count", "invalid_type")
        if "cost_sharing_method" in occupancy:
            draft.method = self._enum(
                occupancy["cost_sharing_method"],
                ("occupancy", "cost_sharing_method"),
                COST_SHARING_METHODS,
            )

    def _advertised(self, value: object, draft: _Draft) -> None:
        path = ("advertised_price",)
        advertised = self._object(value, path, ("amount", "currency"), ("amount", "currency"))
        if advertised is None:
            return
        if "amount" in advertised and (
            parsed := self._decimal(advertised["amount"], (*path, "amount"))
        ):
            draft.advertised, draft.advertised_text = parsed
        if "currency" in advertised:
            draft.advertised_currency = self._currency(advertised["currency"], (*path, "currency"))

    # ---------------- phase 2: field semantics, only on fields that passed phase 1
    def _money_amount(
        self,
        pointer: str,
        amount: Fraction | None,
        text: str | None,
        currency: str | None,
        maximum: Fraction,
    ) -> None:
        if amount is None or text is None:
            return
        if amount > maximum:
            self._add(pointer, "value_out_of_range")
        elif currency is not None and significant_places(text) > self._minor_units[currency]:
            self._add(pointer, "too_many_decimal_places")  # needs a valid currency (§5.4)

    def _phase2(self, draft: _Draft) -> None:
        if draft.distance is not None and draft.distance_unit is not None:  # needs a valid unit
            km = distance_to_km(draft.distance, draft.distance_unit)
            if not 0 < km <= MAX_DISTANCE_KM:
                self._add("/trip/distance/value", "value_out_of_range")
        if draft.price is not None and draft.price > MAX_ENERGY_PRICE:
            self._add("/energy_price/amount", "value_out_of_range")
        # Compared as a day difference: evaluation_date + 1 day overflows on 9999-12-31.
        if (
            draft.observed_on is not None
            and (draft.observed_on - self._evaluation_date).days > FUTURE_TOLERANCE_DAYS
        ):
            self._add("/energy_price/observed_on", "date_in_future")
        for index, expense in enumerate(draft.expenses or []):
            self._money_amount(
                json_pointer("additional_expenses", index, "amount"),
                expense.amount,
                expense.amount_text,
                expense.currency,
                MAX_EXPENSE_AMOUNT,
            )
        if draft.occupant_count is not None and not (
            OCCUPANT_COUNT_MIN <= draft.occupant_count <= OCCUPANT_COUNT_MAX
        ):
            self._add("/occupancy/occupant_count", "value_out_of_range")
        self._money_amount(
            "/advertised_price/amount",
            draft.advertised,
            draft.advertised_text,
            draft.advertised_currency,
            MAX_ADVERTISED_PRICE,
        )

    # ---------------- phase 3: cross-field, only when phases 1-2 are clean
    def _phase3(self, request: ParsedRequest) -> None:
        liquid = is_liquid(request.energy_type)
        consumption_unit_ok = (request.consumption_unit in LIQUID_CONSUMPTION_UNITS) == liquid
        price_unit_ok = (request.price_unit in LIQUID_PRICE_UNITS) == liquid
        if not consumption_unit_ok:
            self._add("/vehicle/consumption/unit", "unit_incompatible_with_energy_type")
        if not price_unit_ok:
            self._add("/energy_price/per_unit", "unit_incompatible_with_energy_type")
        # The consumption range depends on the energy type and the consumption unit only, so it
        # is skipped exactly when the consumption unit is incompatible (§5.4 dependency rule;
        # see finding Q-51 for the alternative reading).
        if consumption_unit_ok:
            low, high = hard_range(request.energy_type)
            value = request.consumption
            in_range = (
                value > 0
                and low <= consumption_to_canonical(value, request.consumption_unit) <= high
            )
            if not in_range:
                self._add("/vehicle/consumption/value", "value_out_of_range")
        self._phase3_rating(request, unit_ok=consumption_unit_ok)
        if request.profile is not None:
            km = distance_to_km(request.distance, request.distance_unit)
            total = sum(request.profile.values(), Fraction(0))
            if total == 0 or 100 * abs(total - km) > PROFILE_TOLERANCE_PERCENT * km:
                self._add("/trip/speed_profile", "value_out_of_range")
        for index, expense in enumerate(request.expenses):
            if expense.currency != request.price_currency:
                self._add(
                    json_pointer("additional_expenses", index, "currency"), "currency_mismatch"
                )

    def _phase3_rating(self, request: ParsedRequest, *, unit_ok: bool) -> None:
        """§5.8: a cycle only describes an official rating, and only WLTP has these phases."""
        if request.cycle is None:
            return
        if request.consumption_basis != "official_rating":
            self._add("/vehicle/official_rating", "unsupported_value")
        elif request.phases is not None and request.cycle != "wltp":
            self._add("/vehicle/official_rating/phases", "unsupported_value")
        elif request.phases is not None and unit_ok:
            low, high = hard_range(request.energy_type)
            for phase, value in zip(PHASES, request.phases, strict=True):
                if (
                    value == 0
                    or not low <= consumption_to_canonical(value, request.consumption_unit) <= high
                ):
                    self._add(f"/vehicle/official_rating/phases/{phase}", "value_out_of_range")

    def validate(self, request: object) -> ParsedRequest:
        if not isinstance(request, dict):
            raise OracleMalformedRequestError("the request body must be a JSON object")
        draft = self._phase1(request)
        self._phase2(draft)
        if self._errors:
            raise OracleValidationError(self._errors)
        parsed = _complete(draft)
        self._phase3(parsed)
        if self._errors:
            raise OracleValidationError(self._errors)
        return parsed


def _complete(draft: _Draft) -> ParsedRequest:
    """Narrow a clean draft into a ParsedRequest (every required value is present)."""
    if (
        draft.distance is None
        or draft.distance_unit is None
        or draft.energy_type is None
        or draft.consumption is None
        or draft.consumption_unit is None
        or draft.consumption_basis is None
        or draft.price is None
        or draft.price_currency is None
        or draft.price_unit is None
        or draft.expenses is None
        or draft.occupant_count is None
        or draft.method is None
    ):
        raise AssertionError("unreachable: phase 1 reported no error but a value is missing")
    expenses: list[ParsedExpense] = []
    for expense in draft.expenses:
        if expense.kind is None or expense.amount is None or expense.currency is None:
            raise AssertionError("unreachable: expense passed phase 1 with a missing value")
        expenses.append(ParsedExpense(expense.kind, expense.amount, expense.currency))
    if draft.has_advertised and (draft.advertised is None or draft.advertised_currency is None):
        raise AssertionError("unreachable: advertised price passed phase 1 with a missing value")
    phases = None
    if draft.has_phases:
        if draft.phases is None or len(draft.phases) != len(PHASES):
            raise AssertionError("unreachable: phases passed phase 1 with a missing value")
        phases = tuple(draft.phases[phase] for phase in PHASES)
    return ParsedRequest(
        distance=draft.distance,
        distance_unit=draft.distance_unit,
        energy_type=draft.energy_type,
        consumption=draft.consumption,
        consumption_unit=draft.consumption_unit,
        consumption_basis=draft.consumption_basis,
        price=draft.price,
        price_currency=draft.price_currency,
        price_unit=draft.price_unit,
        observed_on=draft.observed_on,
        expenses=tuple(expenses),
        occupant_count=draft.occupant_count,
        method=draft.method,
        advertised=draft.advertised,
        advertised_currency=draft.advertised_currency,
        cycle=draft.cycle,
        phases=phases,
        profile=draft.profile if draft.has_profile else None,
        has_toll=draft.has_toll,
    )


def _evaluation_instant(evaluated_at: dt.datetime) -> dt.datetime:
    if evaluated_at.tzinfo is None or evaluated_at.utcoffset() is None:
        raise ValueError("evaluated_at must be timezone-aware")
    return evaluated_at.astimezone(dt.UTC).replace(microsecond=0)


def validate(
    request: object, *, evaluated_at: dt.datetime, minor_units: Mapping[str, int]
) -> ParsedRequest:
    """Validate only. Raises OracleValidationError or OracleMalformedRequestError."""
    instant = _evaluation_instant(evaluated_at)
    return _Validator(minor_units, instant.date()).validate(request)


# --------------------------------------------------------------------------- evaluation (§6-§11)
@dataclass(frozen=True)
class ScenarioFigures:
    occupant_count: int
    divisor: int
    exact: ExactRange
    presented: PresentedValues


@dataclass(frozen=True)
class ExactFigures:
    """The exact values behind a result, for property tests."""

    distance_km: Fraction
    consumption_canonical: Fraction
    energy_quantity: Fraction
    unit_price: Fraction
    energy_cost: Fraction
    additional_total: Fraction
    trip_expenses: Fraction
    divisor: int
    contribution: Fraction
    energy_cost_range: ExactRange
    trip_expenses_range: ExactRange
    contribution_range: ExactRange
    presented_energy_cost: PresentedValues
    presented_trip_expenses: PresentedValues
    presented_contribution: PresentedValues
    scenarios: tuple[ScenarioFigures, ...]


@dataclass(frozen=True)
class OracleResult:
    body: JsonObject
    figures: ExactFigures


def _typical_range_params(energy_type: str, unit: str) -> JsonObject:
    low, high = typical_range(energy_type)
    first, second = sorted(
        (consumption_from_canonical(low, unit), consumption_from_canonical(high, unit))
    )
    return {
        "typical_min": format_inward(first, round_up=True),
        "typical_max": format_inward(second, round_up=False),
        "unit": unit,
    }


@dataclass(frozen=True)
class RatingOutcome:
    """§5.8: the consumption used, and what was done to the rating to get there."""

    used: Fraction
    band: Band
    steps: tuple[JsonObject, ...]
    notes: tuple[JsonObject, ...]


def _apply_rating(parsed: ParsedRequest, rated: Fraction, unit: str) -> RatingOutcome:
    band = BANDS[parsed.consumption_basis]
    if parsed.consumption_basis != "official_rating":
        return RatingOutcome(rated, band, (), ())
    understate: JsonObject = {"code": "official_rating_may_understate"}
    if parsed.cycle is None:
        return RatingOutcome(rated, band, (), (understate,))
    used = rated
    steps: list[JsonObject] = []
    notes: list[JsonObject] = []
    if parsed.phases is not None and parsed.profile is not None:
        kilometres = [parsed.profile.get(name, Fraction(0)) for name in SPEED_BANDS]
        total = sum(kilometres, Fraction(0))
        used = Fraction(0)
        share_params: JsonObject = {}
        for phase, km, figure in zip(PHASES, kilometres, parsed.phases, strict=True):
            used += km * consumption_to_canonical(figure, parsed.consumption_unit) / total
            share_params[f"{phase}_share_percent"] = format_fixed(100 * km / total, 1)
        steps.append(
            {
                "formula_id": "route_rating",
                "params": {
                    "rated_value": format_fixed(rated, 2),
                    "route_value": format_fixed(used, 2),
                    "unit": unit,
                    **share_params,
                },
            }
        )
        notes.append({"code": "route_speed_matched"})
    if parsed.cycle == "epa_label":
        notes.append({"code": "rating_already_adjusted"})
        return RatingOutcome(used, CORRECTED_BAND, tuple(steps), tuple(notes))
    tenths = WLTP_GAP_TENTHS.get(parsed.energy_type)
    if tenths is None:  # no published gap: the 1.0.0 treatment stays
        return RatingOutcome(used, band, tuple(steps), (*notes, understate))
    gap_text = format_fixed(Fraction(tenths, 10), 1)
    adjusted = used * (1000 + tenths) / 1000
    steps.append(
        {
            "formula_id": "real_world_adjustment",
            "params": {
                "cycle": parsed.cycle,
                "input_value": format_fixed(used, 2),
                "gap_percent": gap_text,
                "adjusted_value": format_fixed(adjusted, 2),
                "unit": unit,
            },
        }
    )
    notes.append({"code": "real_world_gap_applied", "params": {"gap_percent": gap_text}})
    return RatingOutcome(adjusted, CORRECTED_BAND, tuple(steps), tuple(notes))


def _comparison_scale(advertised: Fraction, presented: PresentedValues) -> JsonObject | None:
    """§10.4 drawing positions; ``None`` when there is nothing to draw."""
    largest = max(advertised, presented.high)
    if largest == 0:
        return None

    def position(value: Fraction) -> str:
        return format_fixed(100 * 100 * value / (SCALE_END_PERCENT * largest), 1)

    return {
        "low_percent": position(presented.low),
        "point_percent": position(presented.point),
        "high_percent": position(presented.high),
        "advertised_percent": position(advertised),
    }


def evaluate(
    request: object, *, evaluated_at: dt.datetime, minor_units: Mapping[str, int]
) -> OracleResult:
    """Full evaluation per the spec. ``request`` is the decoded JSON body as sent."""
    instant = _evaluation_instant(evaluated_at)
    evaluation_date = instant.date()
    parsed = _Validator(minor_units, evaluation_date).validate(request)
    assert isinstance(request, dict)
    return _evaluate_valid(request, parsed, instant, minor_units)


def _evaluate_valid(
    request: JsonObject,
    parsed: ParsedRequest,
    instant: dt.datetime,
    minor_units: Mapping[str, int],
) -> OracleResult:
    currency = parsed.price_currency
    minor = minor_units[currency]
    liquid = is_liquid(parsed.energy_type)
    canonical_consumption_unit = "l_per_100km" if liquid else "kwh_per_100km"
    canonical_energy_unit = "l" if liquid else "kwh"

    def money(value: Fraction) -> str:
        return format_fixed(value, minor)

    def quantity(value: Fraction) -> str:
        return format_fixed(value, 2)

    # §6 core calculation, exact.
    distance_km = distance_to_km(parsed.distance, parsed.distance_unit)
    rated = consumption_to_canonical(parsed.consumption, parsed.consumption_unit)
    rating = _apply_rating(parsed, rated, canonical_consumption_unit)
    consumption = rating.used
    band = rating.band
    energy_quantity = distance_km * consumption / 100
    unit_price = price_to_canonical(parsed.price, parsed.price_unit)
    energy_cost = energy_quantity * unit_price
    additional_total = sum((expense.amount for expense in parsed.expenses), Fraction(0))
    trip_expenses = energy_cost + additional_total
    divisor = divisor_for(parsed.occupant_count, parsed.method)
    contribution = trip_expenses / divisor
    quantity_in_price_unit = energy_quantity / CANONICAL_UNITS_PER_PRICE_UNIT[parsed.price_unit]

    # §8 uncertainty range.
    energy_cost_low = energy_cost * (1 - Fraction(band.lower_pct, 100))
    energy_cost_high = energy_cost * (1 + Fraction(band.upper_pct, 100))
    trip_range = ExactRange(
        energy_cost_low + additional_total, trip_expenses, energy_cost_high + additional_total
    )
    energy_range = ExactRange(energy_cost_low, energy_cost, energy_cost_high)

    def contribution_range(scenario_divisor: int) -> ExactRange:
        return ExactRange(
            trip_range.low / scenario_divisor,
            trip_range.point / scenario_divisor,
            trip_range.high / scenario_divisor,
        )

    own_range = contribution_range(divisor)
    presented_energy = present(energy_range, minor)
    presented_trip = present(trip_range, minor)
    presented_contribution = present(own_range, minor)
    scenarios = tuple(
        ScenarioFigures(
            occupant_count=count,
            divisor=divisor_for(count, parsed.method),
            exact=contribution_range(divisor_for(count, parsed.method)),
            presented=present(contribution_range(divisor_for(count, parsed.method)), minor),
        )
        for count in range(OCCUPANT_COUNT_MIN, OCCUPANT_COUNT_MAX + 1)
    )

    distance_in = request["trip"]["distance"]
    consumption_in = request["vehicle"]["consumption"]
    price_in = request["energy_price"]
    band_params = {
        "basis": parsed.consumption_basis,
        "lower_pct": str(band.lower_pct),
        "upper_pct": str(band.upper_pct),
    }
    steps: list[JsonObject] = [
        {
            "formula_id": "distance_to_km",
            "params": {
                "input_value": distance_in["value"],
                "input_unit": parsed.distance_unit,
                "distance_km": quantity(distance_km),
            },
        },
        {
            "formula_id": "consumption_to_canonical",
            "params": {
                "input_value": consumption_in["value"],
                "input_unit": parsed.consumption_unit,
                "canonical_value": quantity(rated),
                "canonical_unit": canonical_consumption_unit,
            },
        },
        *rating.steps,
        {
            "formula_id": "energy_quantity",
            "params": {
                "distance_km": quantity(distance_km),
                "consumption": quantity(consumption),
                "consumption_unit": canonical_consumption_unit,
                "energy_quantity": quantity(energy_quantity),
                "energy_unit": canonical_energy_unit,
            },
        },
        {
            "formula_id": "energy_price_to_canonical",
            "params": {
                "input_amount": price_in["amount"],
                "input_per_unit": parsed.price_unit,
                "canonical_amount": format_fixed(unit_price, 6),
                "canonical_per_unit": canonical_energy_unit,
                "currency": currency,
            },
        },
        {
            "formula_id": "energy_cost",
            "params": {
                "energy_quantity": quantity(energy_quantity),
                "energy_unit": canonical_energy_unit,
                "unit_price": format_fixed(unit_price, 6),
                "energy_cost": money(energy_cost),
                "currency": currency,
            },
        },
        {
            "formula_id": "additional_expenses_total",
            "params": {
                "item_count": str(len(parsed.expenses)),
                "total": money(additional_total),
                "currency": currency,
            },
        },
        {
            "formula_id": "trip_expenses",
            "params": {
                "energy_cost": money(energy_cost),
                "additional_expenses_total": money(additional_total),
                "trip_expenses": money(trip_expenses),
                "currency": currency,
            },
        },
        {
            "formula_id": "contribution_per_passenger",
            "params": {
                "trip_expenses": money(trip_expenses),
                "divisor": str(divisor),
                "contribution": money(contribution),
                "currency": currency,
            },
        },
        {"formula_id": "consumption_band", "params": dict(band_params)},
    ]
    calculation: JsonObject = {
        "distance": {"value": quantity(distance_km), "unit": "km"},
        "consumption_canonical": {
            "value": quantity(consumption),
            "unit": canonical_consumption_unit,
        },
        "energy_quantity": {"value": quantity(energy_quantity), "unit": canonical_energy_unit},
        "energy_quantity_in_price_unit": {
            "value": quantity(quantity_in_price_unit),
            "unit": parsed.price_unit,
        },
        "energy_price_canonical": {
            "amount": format_fixed(unit_price, 6),
            "currency": currency,
            "per_unit": canonical_energy_unit,
        },
        "energy_cost": {"amount": money(energy_cost), "currency": currency},
        "additional_expenses_total": {"amount": money(additional_total), "currency": currency},
        "trip_expenses": {"amount": money(trip_expenses), "currency": currency},
        "suggested_contribution_per_passenger": {
            "amount": money(contribution),
            "currency": currency,
        },
        "steps": steps,
    }
    estimate: JsonObject = {
        "energy_cost": presented_energy.as_json(currency),
        "trip_expenses": presented_trip.as_json(currency),
        "suggested_contribution": presented_contribution.as_json(currency),
        "range_basis": {"source": "consumption_basis", **band_params},
        "contribution_by_occupant_count": [
            {
                "occupant_count": scenario.occupant_count,
                "cost_sharing_divisor": scenario.divisor,
                "suggested_contribution": scenario.presented.as_json(currency),
            }
            for scenario in scenarios
        ],
    }

    # §10 comparison.
    advertised_in = request.get("advertised_price")
    comparison: JsonObject
    if parsed.advertised is None:
        comparison = {"status": "not_requested"}
    elif parsed.advertised_currency != currency:
        comparison = {
            "status": "not_comparable",
            "reason": "currency_mismatch",
            "advertised_price": advertised_in,
        }
    else:
        if parsed.advertised < presented_contribution.low:
            position = "below_range"
        elif parsed.advertised > presented_contribution.high:
            position = "above_range"
        else:
            position = "within_range"
        comparison = {
            "status": "compared",
            "advertised_price": advertised_in,
            "position": position,
            "difference_from_point": {
                "amount": money(parsed.advertised - contribution),
                "currency": currency,
            },
        }
        scale = _comparison_scale(parsed.advertised, presented_contribution)
        if scale is not None:
            comparison["scale"] = scale

    # §5.2 plausibility and §11.1 confidence.
    typical_low, typical_high = typical_range(parsed.energy_type)
    outside_typical = not typical_low <= rated <= typical_high  # the figure as entered (§5.2)
    official_below_typical = (
        liquid and parsed.consumption_basis == "official_rating" and rated < typical_low
    )
    capped_outside_typical = outside_typical and not official_below_typical
    evaluation_date = instant.date()
    age_days = (
        (evaluation_date - parsed.observed_on).days if parsed.observed_on is not None else None
    )
    stale = age_days is not None and age_days > STALE_AFTER_DAYS

    level = band.base_confidence
    factors = [f"consumption_{parsed.consumption_basis}"]
    if capped_outside_typical:
        factors.append("consumption_outside_typical_range")
        level = "low"
    if stale:
        factors.append("energy_price_stale")
        if CONFIDENCE_RANK[level] > CONFIDENCE_RANK["medium"]:
            level = "medium"
    toll_missing = parsed.has_toll is True and all(
        expense.kind != "toll" for expense in parsed.expenses
    )
    if toll_missing:
        factors.append("toll_not_included")
        level = "low"

    # §11.2 codes, each list in table order.
    assumptions: list[JsonObject] = [
        {
            "code": "cost_sharing_method",
            "params": {"method": parsed.method, "divisor": str(divisor)},
        }
    ]
    if parsed.advertised is not None:
        assumptions.append({"code": "advertised_price_per_passenger"})
    assumptions += [{"code": "distance_as_provided"}, {"code": "energy_price_as_provided"}]
    if parsed.observed_on is None:
        assumptions.append({"code": "energy_price_date_unknown"})
    assumptions.append({"code": "consumption_constant_conditions"})
    assumptions.append({"code": "consumption_band", "params": dict(band_params)})
    assumptions += rating.notes
    if not liquid:
        assumptions.append({"code": "ev_charging_losses_may_be_excluded"})

    limitations: list[JsonObject] = [{"code": "excludes_vehicle_operating_costs"}]
    if not any(expense.kind == "toll" for expense in parsed.expenses):
        limitations.append({"code": "no_tolls_included"})
    if comparison["status"] == "not_comparable":
        limitations.append(
            {
                "code": "no_currency_conversion",
                "params": {
                    "estimate_currency": currency,
                    "advertised_currency": parsed.advertised_currency,
                },
            }
        )

    warnings: list[JsonObject] = []
    if capped_outside_typical:
        warnings.append(
            {
                "code": "consumption_outside_typical_range",
                "params": _typical_range_params(parsed.energy_type, parsed.consumption_unit),
            }
        )
    if official_below_typical:
        warnings.append(
            {
                "code": "official_rating_below_typical_range",
                "params": _typical_range_params(parsed.energy_type, parsed.consumption_unit),
            }
        )
    if stale:
        warnings.append(
            {
                "code": "energy_price_stale",
                "params": {"observed_on": price_in["observed_on"], "age_days": str(age_days)},
            }
        )
    if parsed.price == 0:
        warnings.append({"code": "energy_price_zero"})
    if toll_missing:
        warnings.append({"code": "toll_on_route_not_included"})

    inputs_used: JsonObject = {
        "distance": distance_in,
        "consumption": consumption_in,
        "consumption_basis": parsed.consumption_basis,
        "energy_type": parsed.energy_type,
        "energy_price": price_in,
        "additional_expenses": request.get("additional_expenses", []),
        "occupancy": {
            "occupant_count": parsed.occupant_count,
            "cost_sharing_method": parsed.method,
            "cost_sharing_divisor": divisor,
        },
    }
    if advertised_in is not None:
        inputs_used["advertised_price"] = advertised_in
    if "official_rating" in request["vehicle"]:
        inputs_used["official_rating"] = request["vehicle"]["official_rating"]
    for key in ("speed_profile", "has_toll"):
        if key in request["trip"]:
            inputs_used[key] = request["trip"][key]

    body: JsonObject = {
        "contract_version": CONTRACT_VERSION,
        "methodology_version": METHODOLOGY_VERSION,
        "evaluated_at": format_evaluated_at(instant),
        "currency": currency,
        "inputs_used": inputs_used,
        "calculation": calculation,
        "estimate": estimate,
        "comparison": comparison,
        "confidence": {"level": level, "factors": factors},
        "assumptions": assumptions,
        "limitations": limitations,
        "warnings": warnings,
    }
    figures = ExactFigures(
        distance_km=distance_km,
        consumption_canonical=consumption,
        energy_quantity=energy_quantity,
        unit_price=unit_price,
        energy_cost=energy_cost,
        additional_total=additional_total,
        trip_expenses=trip_expenses,
        divisor=divisor,
        contribution=contribution,
        energy_cost_range=energy_range,
        trip_expenses_range=trip_range,
        contribution_range=own_range,
        presented_energy_cost=presented_energy,
        presented_trip_expenses=presented_trip,
        presented_contribution=presented_contribution,
        scenarios=scenarios,
    )
    return OracleResult(body=body, figures=figures)


# --------------------------------------------------------------------------- reference data (§5.6)
def _bounds_in_unit(bounds: tuple[Fraction, Fraction], unit: str) -> tuple[str, str]:
    first, second = sorted(consumption_from_canonical(bound, unit) for bound in bounds)
    return format_inward(first, round_up=True), format_inward(second, round_up=False)


def build_reference_data(minor_units: Mapping[str, int]) -> JsonObject:
    """``GET /v1/reference`` body. Currencies are listed in code order (order is not specified)."""
    consumption_units: list[JsonObject] = []
    for unit in CONSUMPTION_UNITS:
        liquid = unit in LIQUID_CONSUMPTION_UNITS
        hard = LIQUID_HARD_RANGE if liquid else ELECTRIC_HARD_RANGE
        typical = LIQUID_TYPICAL_RANGE if liquid else ELECTRIC_TYPICAL_RANGE
        hard_min, hard_max = _bounds_in_unit(hard, unit)
        typical_min, typical_max = _bounds_in_unit(typical, unit)
        consumption_units.append(
            {
                "unit": unit,
                "hard_min": hard_min,
                "hard_max": hard_max,
                "typical_min": typical_min,
                "typical_max": typical_max,
            }
        )
    energy_types: list[JsonObject] = [
        {
            "energy_type": energy_type,
            "consumption_units": list(LIQUID_CONSUMPTION_UNITS),
            "price_units": list(LIQUID_PRICE_UNITS),
        }
        for energy_type in LIQUID_ENERGY_TYPES
    ]
    energy_types.append(
        {
            "energy_type": "electricity",
            "consumption_units": list(ELECTRIC_CONSUMPTION_UNITS),
            "price_units": list(ELECTRIC_PRICE_UNITS),
        }
    )
    return {
        "contract_version": CONTRACT_VERSION,
        "methodology_version": METHODOLOGY_VERSION,
        "energy_types": energy_types,
        "currencies": [
            {"code": code, "minor_units": minor_units[code]} for code in sorted(minor_units)
        ],
        "consumption_units": consumption_units,
        "consumption_bases": [
            {
                "basis": basis,
                "lower_pct": str(BANDS[basis].lower_pct),
                "upper_pct": str(BANDS[basis].upper_pct),
                "base_confidence": BANDS[basis].base_confidence,
            }
            for basis in CONSUMPTION_BASES
        ],
        "bounds": {
            "max_distance_km": format_exact(MAX_DISTANCE_KM, 0),
            "occupant_count_min": OCCUPANT_COUNT_MIN,
            "occupant_count_max": OCCUPANT_COUNT_MAX,
            "max_additional_expenses": MAX_EXPENSES,
            "max_energy_price": format_exact(MAX_ENERGY_PRICE, 0),
            "max_expense_amount": format_exact(MAX_EXPENSE_AMOUNT, 0),
            "max_advertised_price": format_exact(MAX_ADVERTISED_PRICE, 0),
        },
        "stale_price_threshold_days": STALE_AFTER_DAYS,
        "defaults": {"cost_sharing_method": DEFAULT_COST_SHARING_METHOD},
    }
