"""Hypothesis strategies for evaluation requests (Agent 5).

Strategies produce plain JSON-compatible request bodies plus the injected evaluation instant,
so the same cases can feed the independent oracle and, in wave 2, the HTTP API through
``create_app(clock=...)``.

* ``evaluation_cases`` - valid requests across every energy type, unit, basis, currency
  exponent (0/2/3), expense shape, sharing method and occupant count, strongly biased toward
  rounding boundaries: limit edges in every input unit, typical-range edges, staleness
  31/32 days, ``observed_on`` = evaluation date + 1, UTC midnight, contribution bounds that
  land exactly on decade edges or step multiples, and advertised prices on presented bounds.
* ``invalid_cases`` - requests with known mutations and the exact expected 422 error set,
  for every error code, plus multi-error and phase-3-suppression combinations (spec §5.4).

The expected error sets are derived from the mutation, not from the oracle, so comparing them
with the oracle checks the oracle's validator too.
"""

from __future__ import annotations

import copy
import datetime as dt
import json
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from fractions import Fraction
from typing import Any, Final

from hypothesis import assume
from hypothesis import strategies as st

from tests.verification import oracle as spec
from tests.verification.fixture_data import FIXTURE_MINOR_UNITS

type JsonObject = dict[str, Any]
type Path = tuple[str | int, ...]

DEFAULT_EVALUATED_AT: Final = dt.datetime(2026, 12, 3, 12, 0, 0, tzinfo=dt.UTC)
MAX_INPUT_PLACES: Final = 6
ONE_MILLIONTH: Final = Fraction(1, 10**MAX_INPUT_PLACES)
LARGEST_DECIMAL_INPUT: Final = Fraction(10**18 - 1, 10**MAX_INPUT_PLACES)  # 999999999999.999999


@dataclass(frozen=True)
class EvaluationCase:
    evaluated_at: dt.datetime
    request: JsonObject


@dataclass(frozen=True)
class InvalidCase:
    evaluated_at: dt.datetime
    request: Any  # may contain intentionally wrong JSON types
    expected_errors: frozenset[tuple[str, str]]
    description: str


# --------------------------------------------------------------------------- decimal helpers
def is_representable(value: Fraction, places: int = MAX_INPUT_PLACES) -> bool:
    return value >= 0 and (value * 10**places).denominator == 1


def minimal_places(value: Fraction) -> int:
    for places in range(MAX_INPUT_PLACES + 1):
        if (value * 10**places).denominator == 1:
            return places
    raise ValueError(f"{value} needs more than {MAX_INPUT_PLACES} decimal places")


def floor_to(value: Fraction, places: int) -> Fraction:
    return Fraction(spec.floor_fraction(value * 10**places), 10**places)


def ceil_to(value: Fraction, places: int) -> Fraction:
    return Fraction(spec.ceil_fraction(value * 10**places), 10**places)


def near(value: Fraction) -> list[Fraction]:
    """Exact value (if representable) and its neighbours at 2 and 6 decimal places."""
    candidates = [value] if is_representable(value) else []
    for places in (2, MAX_INPUT_PLACES):
        low, high = floor_to(value, places), ceil_to(value, places)
        step = Fraction(1, 10**places)
        candidates += [low, high, low - step, high + step]
    return candidates


@st.composite
def spelled(draw: st.DrawFn, value: Fraction) -> str:
    """A valid decimal string for ``value``, sometimes with insignificant trailing zeros."""
    places = minimal_places(value)
    extra = draw(st.integers(0, MAX_INPUT_PLACES - places)) if draw(st.booleans()) else 0
    return spec.format_exact(value, places + extra)


@st.composite
def decimal_strings(
    draw: st.DrawFn,
    low: Fraction,
    high: Fraction,
    *,
    low_inclusive: bool = True,
    max_places: int = MAX_INPUT_PLACES,
    boundaries: Sequence[Fraction] = (),
) -> str:
    """Valid decimal strings in ``[low, high]`` (or ``(low, high]``), biased to ``boundaries``."""

    def accepted(value: Fraction) -> bool:
        inside = (low <= value if low_inclusive else low < value) and value <= high
        return inside and is_representable(value, max_places)

    edges = sorted({value for value in boundaries if accepted(value)})
    use_edge = draw(st.booleans())
    if edges and use_edge:
        value = draw(st.sampled_from(edges))
    else:
        places = draw(st.integers(0, max_places))
        scale = 10**places
        first = spec.ceil_fraction(low * scale)
        if not low_inclusive and Fraction(first, scale) == low:
            first += 1
        last = spec.floor_fraction(high * scale)
        if first > last:
            places, scale = max_places, 10**max_places
            first = spec.floor_fraction(low * scale) + 1
            last = spec.floor_fraction(high * scale)
        value = Fraction(draw(st.integers(first, last)), scale)
    return draw(spelled(value))


# --------------------------------------------------------------------------- input ranges
def max_distance_in(unit: str) -> Fraction:
    return spec.MAX_DISTANCE_KM / spec.distance_to_km(Fraction(1), unit)


def consumption_bounds_in(
    energy_type: str, unit: str, *, typical: bool = False
) -> tuple[Fraction, Fraction]:
    """Exact accepted (hard) or typical range of an input unit (inverse units swap ends)."""
    canonical = spec.typical_range(energy_type) if typical else spec.hard_range(energy_type)
    first, second = sorted(spec.consumption_from_canonical(bound, unit) for bound in canonical)
    return first, second


def units_for(energy_type: str) -> tuple[tuple[str, ...], tuple[str, ...]]:
    if spec.is_liquid(energy_type):
        return spec.LIQUID_CONSUMPTION_UNITS, spec.LIQUID_PRICE_UNITS
    return spec.ELECTRIC_CONSUMPTION_UNITS, spec.ELECTRIC_PRICE_UNITS


def distances(unit: str) -> st.SearchStrategy[str]:
    maximum = max_distance_in(unit)
    return decimal_strings(
        Fraction(0),
        maximum,
        low_inclusive=False,
        boundaries=[ONE_MILLIONTH, Fraction(1, 100), Fraction(1), *near(maximum)],
    )


def consumptions(energy_type: str, unit: str) -> st.SearchStrategy[str]:
    hard_low, hard_high = consumption_bounds_in(energy_type, unit)
    typical_low, typical_high = consumption_bounds_in(energy_type, unit, typical=True)
    return decimal_strings(
        hard_low,
        hard_high,
        boundaries=[*near(hard_low), *near(hard_high), *near(typical_low), *near(typical_high)],
    )


def energy_prices() -> st.SearchStrategy[str]:
    maximum = spec.MAX_ENERGY_PRICE
    return decimal_strings(
        Fraction(0),
        maximum,
        boundaries=[
            Fraction(0),
            ONE_MILLIONTH,
            Fraction(1, 100),
            Fraction(1),
            maximum,
            maximum - ONE_MILLIONTH,
        ],
    )


def money_amounts(minor_units: int, maximum: Fraction) -> st.SearchStrategy[str]:
    unit = Fraction(1, 10**minor_units)
    return decimal_strings(
        Fraction(0),
        maximum,
        max_places=minor_units,
        boundaries=[Fraction(0), unit, Fraction(1), maximum - unit, maximum],
    )


# --------------------------------------------------------------------------- instants and dates
_EDGE_TIMES: Final = (
    dt.time(0, 0, 0),
    dt.time(0, 0, 0, 1),
    dt.time(12, 0, 0),
    dt.time(23, 59, 59),
    dt.time(23, 59, 59, 999_999),
)
_FIRST_DAY: Final = dt.date(2000, 1, 1)
_LAST_DAY: Final = dt.date(2099, 12, 31)


def evaluation_instants() -> st.SearchStrategy[dt.datetime]:
    """Timezone-aware UTC instants, biased to the fixture instant and UTC day edges."""
    edges = st.builds(
        lambda day, time: dt.datetime.combine(day, time, tzinfo=dt.UTC),
        st.dates(min_value=_FIRST_DAY, max_value=_LAST_DAY),
        st.sampled_from(_EDGE_TIMES),
    )
    anywhere = st.datetimes(
        min_value=dt.datetime(2000, 1, 1, tzinfo=dt.UTC).replace(tzinfo=None),
        max_value=dt.datetime(2099, 12, 31, tzinfo=dt.UTC).replace(tzinfo=None),
        timezones=st.just(dt.UTC),
    )
    return st.one_of(st.just(DEFAULT_EVALUATED_AT), edges, anywhere)


def evaluation_date(evaluated_at: dt.datetime) -> dt.date:
    return evaluated_at.astimezone(dt.UTC).date()


def observed_on_offsets() -> st.SearchStrategy[int]:
    """Days relative to the evaluation date; all accepted (<= +1). 31 fresh, 32 stale (L11)."""
    return st.one_of(
        st.sampled_from([1, 0, -1, -30, -31, -32, -33, -365]),
        st.integers(min_value=-3650, max_value=1),
    )


# --------------------------------------------------------------------------- request parts
@st.composite
def retrieved_at_values(draw: st.DrawFn, instant: dt.datetime) -> str:
    """Accepted ``retrieved_at`` spellings (spec §5.4 Q-52): T/t, Z/z or a numeric offset,
    optional fraction of any length."""
    utc = instant.astimezone(dt.UTC)
    offset_minutes = draw(st.sampled_from([0, 0, 60, -300, 330, 23 * 60 + 59, -(23 * 60 + 59)]))
    local = utc + dt.timedelta(minutes=offset_minutes)
    separator = draw(st.sampled_from(["T", "t"]))
    fraction = draw(st.sampled_from(["", ".0", ".5", ".123456", ".123456789"]))
    if offset_minutes == 0 and draw(st.booleans()):
        suffix = draw(st.sampled_from(["Z", "z"]))
    else:
        sign = "-" if offset_minutes < 0 else "+"
        hours, minutes = divmod(abs(offset_minutes), 60)
        suffix = f"{sign}{hours:02d}:{minutes:02d}"
    return (
        f"{local.year:04d}-{local.month:02d}-{local.day:02d}{separator}"
        f"{local.hour:02d}:{local.minute:02d}:{local.second:02d}{fraction}{suffix}"
    )


@st.composite
def sources(draw: st.DrawFn, evaluated_at: dt.datetime) -> JsonObject:
    if draw(st.integers(0, 3)) > 0:
        return {"kind": "user_entered"}
    retrieved = evaluated_at - dt.timedelta(seconds=draw(st.integers(0, 10**7)))
    return {
        "kind": "provider",
        "provider_id": draw(st.from_regex(r"[a-z0-9_.-]{1,64}", fullmatch=True)),
        "retrieved_at": draw(retrieved_at_values(retrieved)),
    }


@st.composite
def expenses(
    draw: st.DrawFn, currency: str, minor_units: int, evaluated_at: dt.datetime
) -> JsonObject:
    return {
        "kind": draw(st.sampled_from(spec.EXPENSE_KINDS)),
        "amount": draw(money_amounts(minor_units, spec.MAX_EXPENSE_AMOUNT)),
        "currency": currency,
        "source": draw(sources(evaluated_at)),
    }


def _add_route_and_rating(draw: st.DrawFn, request: JsonObject) -> None:
    """Methodology 1.1.0 inputs (§5.8), valid for this request; each is often left out."""
    trip, vehicle = request["trip"], request["vehicle"]
    if draw(st.booleans()):
        trip["has_toll"] = draw(st.booleans())
    if vehicle["consumption_basis"] == "official_rating" and draw(st.integers(0, 3)) > 0:
        rating: JsonObject = {"cycle": draw(st.sampled_from(spec.CYCLES))}
        if rating["cycle"] == "wltp" and draw(st.integers(0, 3)) > 0:
            figures = consumptions(vehicle["energy_type"], vehicle["consumption"]["unit"])
            rating["phases"] = {phase: draw(figures) for phase in spec.PHASES}
        vehicle["official_rating"] = rating
    if draw(st.integers(0, 2)) == 0:
        return
    distance = trip["distance"]
    km = spec.distance_to_km(spec.parse_decimal(distance["value"]), distance["unit"])
    target = km * draw(st.sampled_from([Fraction(1), Fraction(95, 100), Fraction(105, 100)]))
    bands = draw(st.lists(st.sampled_from(spec.SPEED_BANDS), unique=True, min_size=1))
    weights = [draw(st.integers(0, 10)) for _ in bands]
    weights[0] += 1
    parts = [floor_to(target * weight / sum(weights), MAX_INPUT_PLACES) for weight in weights]
    if sum(parts) == 0 or 100 * abs(sum(parts) - km) > spec.PROFILE_TOLERANCE_PERCENT * km:
        return  # a distance too short to split, or a rounding just outside the tolerance
    trip["speed_profile"] = [
        {"speed_band": band, "distance_km": draw(spelled(part))}
        for band, part in zip(bands, parts, strict=True)
    ]


@st.composite
def valid_requests(
    draw: st.DrawFn,
    evaluated_at: dt.datetime = DEFAULT_EVALUATED_AT,
    minor_units: Mapping[str, int] = FIXTURE_MINOR_UNITS,
) -> JsonObject:
    """A request the spec accepts (phases 1-3 clean) at ``evaluated_at``."""
    currencies = sorted(minor_units)
    energy_type = draw(st.sampled_from(spec.ENERGY_TYPES))
    consumption_units, price_units = units_for(energy_type)
    consumption_unit = draw(st.sampled_from(consumption_units))
    distance_unit = draw(st.sampled_from(spec.DISTANCE_UNITS))
    currency = draw(st.sampled_from(currencies))
    minor = minor_units[currency]

    energy_price: JsonObject = {
        "amount": draw(energy_prices()),
        "currency": currency,
        "per_unit": draw(st.sampled_from(price_units)),
        "source": draw(sources(evaluated_at)),
    }
    if draw(st.integers(0, 3)) > 0:
        offset = draw(observed_on_offsets())
        energy_price["observed_on"] = (
            evaluation_date(evaluated_at) + dt.timedelta(days=offset)
        ).isoformat()

    request: JsonObject = {
        "trip": {
            "distance": {
                "value": draw(distances(distance_unit)),
                "unit": distance_unit,
                "source": draw(sources(evaluated_at)),
            }
        },
        "vehicle": {
            "energy_type": energy_type,
            "consumption": {
                "value": draw(consumptions(energy_type, consumption_unit)),
                "unit": consumption_unit,
                "source": draw(sources(evaluated_at)),
            },
            "consumption_basis": draw(st.sampled_from(spec.CONSUMPTION_BASES)),
        },
        "energy_price": energy_price,
        "occupancy": {
            "occupant_count": draw(st.integers(spec.OCCUPANT_COUNT_MIN, spec.OCCUPANT_COUNT_MAX)),
            "cost_sharing_method": draw(st.sampled_from(spec.COST_SHARING_METHODS)),
        },
    }
    if draw(st.integers(0, 4)) > 0:  # sometimes omitted entirely (echoed as [])
        count = draw(
            st.one_of(st.sampled_from([0, 1, spec.MAX_EXPENSES]), st.integers(0, spec.MAX_EXPENSES))
        )
        request["additional_expenses"] = [
            draw(expenses(currency, minor, evaluated_at)) for _ in range(count)
        ]
    if draw(st.booleans()):
        advertised_currency = (
            currency if draw(st.integers(0, 4)) > 0 else draw(st.sampled_from(currencies))
        )
        request["advertised_price"] = {
            "amount": draw(
                money_amounts(minor_units[advertised_currency], spec.MAX_ADVERTISED_PRICE)
            ),
            "currency": advertised_currency,
        }
    _add_route_and_rating(draw, request)
    return request


# Inverse units let a uncertainty factor's odd prime (3 in 6/5, 9 in 9/10, 11 in 11/10) cancel,
# so an exact contribution bound can be placed on a chosen value.
_TARGET_UNITS: Final = {"km_per_l": "l", "km_per_kwh": "kwh"}
_TARGET_MANTISSAS: Final = (
    Fraction(1),
    Fraction(1, 1) * 10,
    Fraction(99, 10),
    Fraction(999, 100),
    Fraction(101, 100),
    Fraction(5, 2),
    Fraction(5),
    Fraction(15, 2),
    Fraction(95, 10),
)


def _odd_part(value: int) -> int:
    while value % 2 == 0:
        value //= 2
    while value % 5 == 0:
        value //= 5
    return value


@st.composite
def targeted_requests(
    draw: st.DrawFn,
    evaluated_at: dt.datetime = DEFAULT_EVALUATED_AT,
    minor_units: Mapping[str, int] = FIXTURE_MINOR_UNITS,
) -> JsonObject:
    """A request whose exact contribution low, point or high equals a chosen boundary value
    (a power of ten, just below one, or a step multiple)."""
    unit = draw(st.sampled_from(sorted(_TARGET_UNITS)))
    energy_type = (
        "electricity" if unit == "km_per_kwh" else draw(st.sampled_from(spec.LIQUID_ENERGY_TYPES))
    )
    basis = draw(st.sampled_from(spec.CONSUMPTION_BASES))
    band = spec.BANDS[basis]
    which = draw(st.sampled_from(("low", "point", "high")))
    factor = {
        "low": 1 - Fraction(band.lower_pct, 100),
        "point": Fraction(1),
        "high": 1 + Fraction(band.upper_pct, 100),
    }[which]
    scale = draw(
        st.sampled_from(
            [Fraction(1, 2), Fraction(1), Fraction(2), Fraction(4), Fraction(5, 2), Fraction(5)]
        )
    )
    consumption = _odd_part(factor.numerator) * scale * draw(st.sampled_from([1, 2, 3]))
    hard_low, hard_high = consumption_bounds_in(energy_type, unit)
    assume(hard_low <= consumption <= hard_high)

    currency = draw(st.sampled_from(sorted(minor_units)))
    minor = minor_units[currency]
    occupant_count = draw(st.integers(spec.OCCUPANT_COUNT_MIN, spec.OCCUPANT_COUNT_MAX))
    method = draw(st.sampled_from(spec.COST_SHARING_METHODS))
    divisor = spec.divisor_for(occupant_count, method)
    target = draw(st.sampled_from(_TARGET_MANTISSAS)) * Fraction(10) ** draw(st.integers(-minor, 5))

    # contribution bound = distance / consumption * price * factor / divisor  (inverse unit)
    distance_times_price = target * divisor * consumption / factor
    price_exponent = spec.decade_exponent(distance_times_price) - draw(st.integers(0, 3))
    price = Fraction(10) ** price_exponent
    distance = distance_times_price / price
    assume(Fraction(0) < distance <= spec.MAX_DISTANCE_KM and is_representable(distance))
    assume(price <= spec.MAX_ENERGY_PRICE and is_representable(price))

    return {
        "trip": {
            "distance": {
                "value": draw(spelled(distance)),
                "unit": "km",
                "source": {"kind": "user_entered"},
            }
        },
        "vehicle": {
            "energy_type": energy_type,
            "consumption": {
                "value": draw(spelled(consumption)),
                "unit": unit,
                "source": {"kind": "user_entered"},
            },
            "consumption_basis": basis,
        },
        "energy_price": {
            "amount": draw(spelled(price)),
            "currency": currency,
            "per_unit": _TARGET_UNITS[unit],
            "source": {"kind": "user_entered"},
        },
        "additional_expenses": [],
        "occupancy": {"occupant_count": occupant_count, "cost_sharing_method": method},
    }


def _with_advertised_on_bound(
    draw: st.DrawFn,
    request: JsonObject,
    evaluated_at: dt.datetime,
    minor_units: Mapping[str, int],
) -> JsonObject:
    """Place the advertised price on a presented contribution bound, or one minor unit off."""
    base = copy.deepcopy(request)
    base.pop("advertised_price", None)
    result = spec.evaluate(base, evaluated_at=evaluated_at, minor_units=minor_units)
    presented = result.figures.presented_contribution
    currency = result.body["currency"]
    minor_unit = Fraction(1, 10 ** minor_units[currency])
    anchor = draw(st.sampled_from([presented.low, presented.point, presented.high]))
    value = anchor + draw(st.sampled_from([0, 0, -1, 1])) * minor_unit
    if value < 0 or value > spec.MAX_ADVERTISED_PRICE:
        value = anchor
    assume(value <= spec.MAX_ADVERTISED_PRICE)
    base["advertised_price"] = {"amount": draw(spelled(value)), "currency": currency}
    return base


@st.composite
def evaluation_cases(
    draw: st.DrawFn, minor_units: Mapping[str, int] = FIXTURE_MINOR_UNITS
) -> EvaluationCase:
    """Valid cases with their evaluation instant (the API clock in wave 2)."""
    evaluated_at = draw(evaluation_instants())
    request = draw(
        st.one_of(
            valid_requests(evaluated_at, minor_units), targeted_requests(evaluated_at, minor_units)
        )
    )
    if draw(st.integers(0, 2)) == 0:
        request = _with_advertised_on_bound(draw, request, evaluated_at, minor_units)
    return EvaluationCase(evaluated_at=evaluated_at, request=request)


# --------------------------------------------------------------------------- invalid requests
ERROR_CODES: Final = (
    "unknown_field",
    "required",
    "invalid_type",
    "unsupported_value",
    "too_many_items",
    "invalid_decimal",
    "unknown_currency",
    "value_out_of_range",
    "too_many_decimal_places",
    "date_in_future",
    "unit_incompatible_with_energy_type",
    "currency_mismatch",
)


@dataclass(frozen=True)
class Mutation:
    errors: frozenset[tuple[str, str]]
    groups: frozenset[str]
    description: str


@dataclass(frozen=True)
class _Context:
    evaluated_at: dt.datetime
    minor_units: Mapping[str, int]
    original: JsonObject  # the valid request before any mutation: catalogues are read from it


type MutationFn = Callable[
    [st.DrawFn, JsonObject, _Context, frozenset[str] | None], Mutation | None
]


def _group(path: Path) -> str:
    return str(path[0]) if path else "root"


def _get(document: Any, path: Path) -> Any:
    node = document
    for part in path:
        node = node[part]
    return node


def _set(document: Any, path: Path, value: object) -> None:
    _get(document, path[:-1])[path[-1]] = value


def _delete(document: Any, path: Path) -> None:
    del _get(document, path[:-1])[path[-1]]


def _single(path: Path, code: str, description: str) -> Mutation:
    return Mutation(
        frozenset({(spec.json_pointer(*path), code)}), frozenset({_group(path)}), description
    )


def _expense_count(request: JsonObject) -> int:
    return len(request.get("additional_expenses", []))


def _source_paths(request: JsonObject) -> list[Path]:
    paths: list[Path] = [
        ("trip", "distance", "source"),
        ("vehicle", "consumption", "source"),
        ("energy_price", "source"),
    ]
    paths += [("additional_expenses", index, "source") for index in range(_expense_count(request))]
    return paths


def _profile_rows(request: JsonObject) -> range:
    return range(len(request["trip"].get("speed_profile", [])))


def _object_specs(request: JsonObject) -> list[tuple[Path, tuple[str, ...], tuple[str, ...]]]:
    """(path, allowed keys, required keys) of every object in a valid request."""
    specs: list[tuple[Path, tuple[str, ...], tuple[str, ...]]] = [
        ((), spec._ROOT_KEYS, spec._ROOT_REQUIRED),
        (("trip",), ("distance", "speed_profile", "has_toll"), ("distance",)),
        (("trip", "distance"), ("value", "unit", "source"), ("value", "unit", "source")),
        (
            ("vehicle",),
            ("energy_type", "consumption", "consumption_basis", "official_rating"),
            ("energy_type", "consumption", "consumption_basis"),
        ),
        (("vehicle", "consumption"), ("value", "unit", "source"), ("value", "unit", "source")),
        (
            ("energy_price",),
            ("amount", "currency", "per_unit", "observed_on", "source"),
            ("amount", "currency", "per_unit", "source"),
        ),
        (
            ("occupancy",),
            ("occupant_count", "cost_sharing_method"),
            ("occupant_count", "cost_sharing_method"),
        ),
    ]
    row_keys = ("speed_band", "distance_km")
    specs += [
        (("trip", "speed_profile", index), row_keys, row_keys) for index in _profile_rows(request)
    ]
    rating = request["vehicle"].get("official_rating")
    if rating is not None:
        path: Path = ("vehicle", "official_rating")
        specs.append((path, ("cycle", "phases"), ("cycle",)))
        if "phases" in rating:
            specs.append(((*path, "phases"), spec.PHASES, spec.PHASES))
    expense_keys = ("kind", "amount", "currency", "source")
    specs += [
        (("additional_expenses", index), expense_keys, expense_keys)
        for index in range(_expense_count(request))
    ]
    if "advertised_price" in request:
        specs.append((("advertised_price",), ("amount", "currency"), ("amount", "currency")))
    for path in _source_paths(request):
        if _get(request, path)["kind"] == "provider":
            specs.append((path, spec._SOURCE_KEYS, spec._SOURCE_KEYS))
        else:
            specs.append((path, ("kind",), ("kind",)))  # provider fields are unknown here (§5.4)
    return specs


def _decimal_paths(request: JsonObject) -> list[Path]:
    paths: list[Path] = [
        ("trip", "distance", "value"),
        ("vehicle", "consumption", "value"),
        ("energy_price", "amount"),
    ]
    paths += [("additional_expenses", index, "amount") for index in range(_expense_count(request))]
    if "advertised_price" in request:
        paths.append(("advertised_price", "amount"))
    paths += [("trip", "speed_profile", index, "distance_km") for index in _profile_rows(request)]
    if "phases" in request["vehicle"].get("official_rating", {}):
        paths += [("vehicle", "official_rating", "phases", phase) for phase in spec.PHASES]
    return paths


def _enum_paths(request: JsonObject) -> list[tuple[Path, tuple[str, ...]]]:
    paths: list[tuple[Path, tuple[str, ...]]] = [
        (("trip", "distance", "unit"), spec.DISTANCE_UNITS),
        (("vehicle", "energy_type"), spec.ENERGY_TYPES),
        (("vehicle", "consumption", "unit"), spec.CONSUMPTION_UNITS),
        (("vehicle", "consumption_basis"), spec.CONSUMPTION_BASES),
        (("energy_price", "per_unit"), spec.PRICE_UNITS),
        (("occupancy", "cost_sharing_method"), spec.COST_SHARING_METHODS),
    ]
    paths += [
        (("additional_expenses", index, "kind"), spec.EXPENSE_KINDS)
        for index in range(_expense_count(request))
    ]
    paths += [((*path, "kind"), spec.SOURCE_KINDS) for path in _source_paths(request)]
    paths += [
        (("trip", "speed_profile", index, "speed_band"), spec.SPEED_BANDS)
        for index in _profile_rows(request)
    ]
    if "official_rating" in request["vehicle"]:
        paths.append((("vehicle", "official_rating", "cycle"), spec.CYCLES))
    return paths


def _currency_paths(request: JsonObject) -> list[Path]:
    paths: list[Path] = [("energy_price", "currency")]
    paths += [
        ("additional_expenses", index, "currency") for index in range(_expense_count(request))
    ]
    if "advertised_price" in request:
        paths.append(("advertised_price", "currency"))
    return paths


def _money_paths(request: JsonObject) -> list[tuple[Path, Path]]:
    """(amount path, currency path) for amounts limited by currency minor units."""
    pairs: list[tuple[Path, Path]] = [
        (("additional_expenses", index, "amount"), ("additional_expenses", index, "currency"))
        for index in range(_expense_count(request))
    ]
    if "advertised_price" in request:
        pairs.append((("advertised_price", "amount"), ("advertised_price", "currency")))
    return pairs


def _choose[T](
    draw: st.DrawFn, items: Sequence[T], groups: frozenset[str] | None, key: Callable[[T], Path]
) -> T | None:
    allowed = [item for item in items if groups is None or _group(key(item)) in groups]
    if not allowed:
        return None
    return draw(st.sampled_from(allowed))


def _identity(path: Path) -> Path:
    return path


def _first(item: tuple[Any, ...]) -> Path:
    path: Path = item[0]
    return path


_JSON_FLOAT_THREE: Final = json.loads("3.0")  # a JSON float token, as a client would send it
_WRONG_SCALARS: Final[tuple[object, ...]] = (0, 350, True, False, None, [], {}, _JSON_FLOAT_THREE)
_WRONG_FOR_OBJECT: Final[tuple[object, ...]] = ("x", 1, True, None, [], [{}])
_WRONG_FOR_ARRAY: Final[tuple[object, ...]] = ("x", 1, True, None, {})
_BAD_DECIMALS: Final = (
    "1e3", "350\n", " 350", "350 ", "\n350", "-5", "+5", "1,5", "01", "00", "1.", ".", ".5", "",
    " ", "1.1234567", "1234567890123", "٣٥٠", "１", "NaN", "Infinity", "0x10", "1_000", "1.0.0",
    "−5", "5-", "1 000",
)  # fmt: skip
_BAD_DATES: Final = (
    "2026-02-30", "2026-2-03", "20261203", "2026-12-03T00:00:00Z", "", "03/12/2026", "2026-13-01",
    "２０２６-１２-０３", "2026-W49-4",
)  # fmt: skip
# M1 clarifications of spec §5.4 (review Q-52): all of these are invalid_type, including a
# leap second and a space instead of ``T``.
_BAD_PROVIDER_IDS: Final = ("", "Mock_Router", "mock router", "mock/router", "x" * 65, "routé")
_BAD_DATE_TIMES: Final = (
    "2026-12-03", "2026-02-30T00:00:00Z", "2026-12-03T24:00:00Z", "2026-12-03T12:00:00",
    "2026-12-03T12:00Z", "yesterday", "", "1764763200", "2026-12-03T23:59:60Z",
    "2016-12-31T23:59:60Z", "2026-12-03 12:00:00Z", "2026-12-03T12:00:00.Z", "2026-12-03T12:00:00+0100",
)  # fmt: skip
_BAD_CURRENCIES: Final = ("XXX", "XAU", "XTS", "UYW", "ABC", "eur", "EU", "EURO", "", " EUR", "€")


def _mutate_unknown_field(
    draw: st.DrawFn, request: JsonObject, ctx: _Context, groups: frozenset[str] | None
) -> Mutation | None:
    chosen = _choose(draw, _object_specs(ctx.original), groups, _first)
    if chosen is None:
        return None
    path, allowed, _ = chosen
    key = draw(
        st.one_of(
            st.sampled_from(
                [
                    "notes",
                    "passenger_count",
                    "advertised_total_all_passengers",
                    "provider_id",
                    "retrieved_at",
                    "a/b",
                    "~0",
                    "",
                ]
            ),
            st.text(st.characters(codec="utf-8"), max_size=8),
        ).filter(lambda name: name not in allowed)
    )
    _get(request, path)[key] = "x"
    return _single(
        (*path, key), "unknown_field", f"unknown field {key!r} at {spec.json_pointer(*path)}"
    )


def _mutate_required(
    draw: st.DrawFn, request: JsonObject, ctx: _Context, groups: frozenset[str] | None
) -> Mutation | None:
    candidates = [
        (*path, key)
        for path, _, required in _object_specs(ctx.original)
        for key in required
        # Deleting ``kind`` from a provider source leaves provider fields whose verdict the
        # spec does not define; skip that combination.
        if not (key == "kind" and _get(ctx.original, path).get("kind") == "provider")
    ]
    path = _choose(draw, candidates, groups, _identity)
    if path is None:
        return None
    _delete(request, path)
    return _single(path, "required", f"delete {spec.json_pointer(*path)}")


def _mutate_invalid_type(
    draw: st.DrawFn, request: JsonObject, ctx: _Context, groups: frozenset[str] | None
) -> Mutation | None:
    targets: list[tuple[Path, Sequence[object]]] = []
    targets += [(path, _WRONG_SCALARS) for path in _decimal_paths(ctx.original)]
    targets += [(path, (1, True, None, [], {})) for path, _ in _enum_paths(ctx.original)]
    targets += [(path, (978, True, None, ["EUR"])) for path in _currency_paths(ctx.original)]
    targets += [(path, _WRONG_FOR_OBJECT) for path, _, _ in _object_specs(ctx.original) if path]
    if "additional_expenses" in request:
        targets.append((("additional_expenses",), _WRONG_FOR_ARRAY))
    targets.append((("trip", "speed_profile"), _WRONG_FOR_ARRAY))
    targets.append((("trip", "has_toll"), ("true", 1, 0, None, [], {})))
    targets.append(
        (
            ("occupancy", "occupant_count"),
            ("3", True, False, None, [3], _JSON_FLOAT_THREE, json.loads("2.0")),
        )
    )
    targets.append((("energy_price", "observed_on"), (*_BAD_DATES, 20261203, None, True)))
    for path in _source_paths(ctx.original):
        if _get(ctx.original, path)["kind"] == "provider":
            targets += [
                ((*path, "provider_id"), (1, None, ["x"], *_BAD_PROVIDER_IDS)),
                ((*path, "retrieved_at"), (1, None, True, *_BAD_DATE_TIMES)),
            ]
    chosen = _choose(draw, targets, groups, _first)
    if chosen is None:
        return None
    path, values = chosen
    # Never replace an object that contains the path of another target with itself.
    value = draw(st.sampled_from(list(values)))
    _set(request, path, copy.deepcopy(value))
    return _single(path, "invalid_type", f"{spec.json_pointer(*path)} := {value!r}")


def _mutate_unsupported_value(
    draw: st.DrawFn, request: JsonObject, ctx: _Context, groups: frozenset[str] | None
) -> Mutation | None:
    chosen = _choose(draw, _enum_paths(ctx.original), groups, _first)
    if chosen is None:
        return None
    path, allowed = chosen
    value = draw(
        st.one_of(
            st.sampled_from(
                [
                    "category_typical",
                    "mpg",
                    "KM",
                    "Gasoline",
                    "hydrogen",
                    "m3",
                    "equal",
                    "fuel",
                    "api",
                    "",
                ]
            ),
            st.text(st.characters(codec="utf-8"), max_size=12),
        ).filter(lambda text: text not in allowed)
    )
    _set(request, path, value)
    return _single(path, "unsupported_value", f"{spec.json_pointer(*path)} := {value!r}")


def _mutate_too_many_items(
    draw: st.DrawFn, request: JsonObject, ctx: _Context, groups: frozenset[str] | None
) -> Mutation | None:
    if groups is not None and "additional_expenses" not in groups:
        return None
    currency = ctx.original["energy_price"]["currency"]
    item = draw(expenses(currency, ctx.minor_units[currency], ctx.evaluated_at))
    garbage: list[object] = [item, {}, 5, {"kind": "fuel", "amount": "-1", "currency": "XXX"}]
    count = draw(st.integers(spec.MAX_EXPENSES + 1, spec.MAX_EXPENSES + 5))
    request["additional_expenses"] = [
        copy.deepcopy(draw(st.sampled_from(garbage))) for _ in range(count)
    ]
    return _single(("additional_expenses",), "too_many_items", f"{count} expenses")


def _mutate_invalid_decimal(
    draw: st.DrawFn, request: JsonObject, ctx: _Context, groups: frozenset[str] | None
) -> Mutation | None:
    path = _choose(draw, _decimal_paths(ctx.original), groups, _identity)
    if path is None:
        return None
    value = draw(
        st.one_of(
            st.sampled_from(_BAD_DECIMALS), st.text(st.characters(codec="utf-8"), max_size=8)
        ).filter(lambda text: spec.DECIMAL_INPUT.fullmatch(text) is None)
    )
    _set(request, path, value)
    return _single(path, "invalid_decimal", f"{spec.json_pointer(*path)} := {value!r}")


def _mutate_unknown_currency(
    draw: st.DrawFn, request: JsonObject, ctx: _Context, groups: frozenset[str] | None
) -> Mutation | None:
    path = _choose(draw, _currency_paths(ctx.original), groups, _identity)
    if path is None:
        return None
    value = draw(
        st.one_of(
            st.sampled_from(_BAD_CURRENCIES), st.from_regex(r"[A-Z]{3}", fullmatch=True)
        ).filter(lambda code: code not in ctx.minor_units)
    )
    _set(request, path, value)
    return _single(path, "unknown_currency", f"{spec.json_pointer(*path)} := {value!r}")


def _above(maximum: Fraction) -> list[Fraction]:
    return [
        floor_to(maximum, MAX_INPUT_PLACES) + ONE_MILLIONTH,
        floor_to(maximum, 0) + 1,
        LARGEST_DECIMAL_INPUT,
    ]


def _mutate_value_out_of_range(
    draw: st.DrawFn, request: JsonObject, ctx: _Context, groups: frozenset[str] | None
) -> Mutation | None:
    """Phase-2 range errors (distance, prices, amounts, occupant_count)."""
    distance_unit = ctx.original["trip"]["distance"]["unit"]
    targets: list[tuple[Path, list[Fraction] | None]] = [
        (("trip", "distance", "value"), [Fraction(0), *_above(max_distance_in(distance_unit))]),
        (("energy_price", "amount"), _above(spec.MAX_ENERGY_PRICE)),
        (("occupancy", "occupant_count"), None),
    ]
    targets += [(path, _above(spec.MAX_EXPENSE_AMOUNT)) for path, _ in _money_paths(ctx.original)]
    chosen = _choose(draw, targets, groups, _first)
    if chosen is None:
        return None
    path, values = chosen
    if values is None:
        count = draw(
            st.one_of(st.sampled_from([0, 1, 9, -1, 100]), st.integers(-(10**6), 10**6)).filter(
                lambda number: not spec.OCCUPANT_COUNT_MIN <= number <= spec.OCCUPANT_COUNT_MAX
            )
        )
        _set(request, path, count)
        return _single(path, "value_out_of_range", f"occupant_count := {count}")
    value = draw(st.sampled_from(values))
    _set(request, path, draw(spelled(value)))
    return _single(path, "value_out_of_range", f"{spec.json_pointer(*path)} := {value}")


def _mutate_too_many_decimal_places(
    draw: st.DrawFn, request: JsonObject, ctx: _Context, groups: frozenset[str] | None
) -> Mutation | None:
    pairs = [
        pair
        for pair in _money_paths(ctx.original)
        if ctx.minor_units[_get(ctx.original, pair[1])] < MAX_INPUT_PLACES
    ]
    chosen = _choose(draw, pairs, groups, _first)
    if chosen is None:
        return None
    amount_path, currency_path = chosen
    minor = ctx.minor_units[_get(ctx.original, currency_path)]
    places = draw(st.integers(minor + 1, MAX_INPUT_PLACES))
    last_digit = draw(st.integers(1, 9))
    whole = draw(st.integers(0, 10**6)) * 10**places
    middle = draw(st.integers(0, 10 ** (places - 1) - 1)) * 10
    value = Fraction(whole + middle + last_digit, 10**places)  # last digit non-zero: significant
    _set(request, amount_path, draw(spelled(value)))
    return _single(
        amount_path, "too_many_decimal_places", f"{spec.json_pointer(*amount_path)} := {value}"
    )


def _mutate_date_in_future(
    draw: st.DrawFn, request: JsonObject, ctx: _Context, groups: frozenset[str] | None
) -> Mutation | None:
    if groups is not None and "energy_price" not in groups:
        return None
    days = draw(st.one_of(st.just(2), st.integers(2, 3650)))
    observed = evaluation_date(ctx.evaluated_at) + dt.timedelta(days=days)
    path: Path = ("energy_price", "observed_on")
    _set(request, path, observed.isoformat())
    return _single(path, "date_in_future", f"observed_on = evaluation date + {days}")


PHASE_12_MUTATIONS: Final[Mapping[str, MutationFn]] = {
    "unknown_field": _mutate_unknown_field,
    "required": _mutate_required,
    "invalid_type": _mutate_invalid_type,
    "unsupported_value": _mutate_unsupported_value,
    "too_many_items": _mutate_too_many_items,
    "invalid_decimal": _mutate_invalid_decimal,
    "unknown_currency": _mutate_unknown_currency,
    "value_out_of_range": _mutate_value_out_of_range,
    "too_many_decimal_places": _mutate_too_many_decimal_places,
    "date_in_future": _mutate_date_in_future,
}


def _other_family_energy_type(draw: st.DrawFn, energy_type: str) -> str:
    if spec.is_liquid(energy_type):
        return "electricity"
    return draw(st.sampled_from(spec.LIQUID_ENERGY_TYPES))


def _phase3_unit_incompatible(draw: st.DrawFn, request: JsonObject, ctx: _Context) -> Mutation:
    del ctx
    energy_type = request["vehicle"]["energy_type"]
    other_consumption_units, other_price_units = units_for(
        _other_family_energy_type(draw, energy_type)
    )
    variant = draw(st.sampled_from(("consumption_unit", "price_unit", "energy_type")))
    consumption_pointer = ("/vehicle/consumption/unit", "unit_incompatible_with_energy_type")
    price_pointer = ("/energy_price/per_unit", "unit_incompatible_with_energy_type")
    if variant == "consumption_unit":
        request["vehicle"]["consumption"]["unit"] = draw(st.sampled_from(other_consumption_units))
        return Mutation(
            frozenset({consumption_pointer}),
            frozenset({"vehicle"}),
            "consumption unit of the other family",
        )
    if variant == "price_unit":
        request["energy_price"]["per_unit"] = draw(st.sampled_from(other_price_units))
        return Mutation(
            frozenset({price_pointer}),
            frozenset({"energy_price"}),
            "price unit of the other family",
        )
    request["vehicle"]["energy_type"] = _other_family_energy_type(draw, energy_type)
    return Mutation(
        frozenset({consumption_pointer, price_pointer}),
        frozenset({"vehicle", "energy_price"}),
        "energy type of the other family",
    )


def _phase3_consumption_out_of_range(
    draw: st.DrawFn, request: JsonObject, ctx: _Context
) -> Mutation:
    del ctx
    energy_type = request["vehicle"]["energy_type"]
    unit = request["vehicle"]["consumption"]["unit"]
    low, high = consumption_bounds_in(energy_type, unit)
    candidates = [
        Fraction(0),
        ceil_to(low, MAX_INPUT_PLACES) - ONE_MILLIONTH,
        floor_to(high, MAX_INPUT_PLACES) + ONE_MILLIONTH,
        floor_to(high, 2) + Fraction(1, 100),
        LARGEST_DECIMAL_INPUT,
    ]
    outside = [value for value in candidates if value >= 0 and not low <= value <= high]
    value = draw(st.sampled_from(outside))
    request["vehicle"]["consumption"]["value"] = draw(spelled(value))
    path: Path = ("vehicle", "consumption", "value")
    return _single(path, "value_out_of_range", f"consumption {value} {unit} outside the hard range")


def _phase3_currency_mismatch(draw: st.DrawFn, request: JsonObject, ctx: _Context) -> Mutation:
    price_currency = request["energy_price"]["currency"]
    others = [code for code in sorted(ctx.minor_units) if code != price_currency]
    items = request.setdefault("additional_expenses", [])
    if not items:
        items.append(
            draw(expenses(price_currency, ctx.minor_units[price_currency], ctx.evaluated_at))
        )
    indices = draw(st.sets(st.integers(0, len(items) - 1), min_size=1))
    errors = set()
    for index in sorted(indices):
        items[index]["currency"] = draw(st.sampled_from(others))
        items[index]["amount"] = draw(
            spelled(Fraction(draw(st.integers(0, 10**6))))
        )  # fits any currency
        errors.add(
            (spec.json_pointer("additional_expenses", index, "currency"), "currency_mismatch")
        )
    return Mutation(
        frozenset(errors), frozenset({"additional_expenses"}), f"{len(indices)} mismatched expenses"
    )


PHASE_3_MUTATIONS: Final[Mapping[str, Callable[[st.DrawFn, JsonObject, _Context], Mutation]]] = {
    "unit_incompatible_with_energy_type": _phase3_unit_incompatible,
    "value_out_of_range": _phase3_consumption_out_of_range,
    "currency_mismatch": _phase3_currency_mismatch,
}


@st.composite
def _base_case(draw: st.DrawFn, minor_units: Mapping[str, int]) -> tuple[_Context, JsonObject]:
    evaluated_at = draw(evaluation_instants())
    request = draw(valid_requests(evaluated_at, minor_units))
    return _Context(evaluated_at, minor_units, copy.deepcopy(request)), request


@st.composite
def invalid_cases(
    draw: st.DrawFn, code: str | None = None, minor_units: Mapping[str, int] = FIXTURE_MINOR_UNITS
) -> InvalidCase:
    """One mutation of a valid request; ``code`` restricts it to one error code."""
    if code is not None and code not in ERROR_CODES:
        raise ValueError(f"unknown error code {code!r}")
    ctx, request = draw(_base_case(minor_units))
    kinds = [(name, 12) for name in PHASE_12_MUTATIONS] + [(name, 3) for name in PHASE_3_MUTATIONS]
    if code is not None:
        kinds = [(name, phase) for name, phase in kinds if name == code]
    name, phase = draw(st.sampled_from(kinds))
    if phase == 3:
        mutation: Mutation | None = PHASE_3_MUTATIONS[name](draw, request, ctx)
    else:
        mutation = PHASE_12_MUTATIONS[name](draw, request, ctx, None)
    assume(mutation is not None)
    assert mutation is not None
    return InvalidCase(
        ctx.evaluated_at, request, mutation.errors, f"[phase {phase}] {mutation.description}"
    )


_GROUPS: Final = (
    "root",
    "trip",
    "vehicle",
    "energy_price",
    "additional_expenses",
    "occupancy",
    "advertised_price",
)


@st.composite
def multi_error_cases(
    draw: st.DrawFn, minor_units: Mapping[str, int] = FIXTURE_MINOR_UNITS
) -> InvalidCase:
    """Two or three phase-1/2 mutations in disjoint parts of the request: all are reported."""
    ctx, request = draw(_base_case(minor_units))
    groups = draw(st.permutations(_GROUPS))
    errors: set[tuple[str, str]] = set()
    descriptions: list[str] = []
    used: set[str] = set()
    wanted = draw(st.integers(2, 3))
    for group in groups:
        if len(descriptions) == wanted:
            break
        name = draw(st.sampled_from(sorted(PHASE_12_MUTATIONS)))
        mutation = PHASE_12_MUTATIONS[name](draw, request, ctx, frozenset({group}))
        if mutation is None or mutation.groups & used:
            continue
        used |= mutation.groups
        errors |= mutation.errors
        descriptions.append(mutation.description)
    assume(len(descriptions) >= 2)
    return InvalidCase(ctx.evaluated_at, request, frozenset(errors), " + ".join(descriptions))


@st.composite
def phase3_suppressed_cases(
    draw: st.DrawFn, minor_units: Mapping[str, int] = FIXTURE_MINOR_UNITS
) -> InvalidCase:
    """A phase-3 defect plus a phase-1/2 error elsewhere: only the latter is reported (X16)."""
    ctx, request = draw(_base_case(minor_units))
    phase3 = PHASE_3_MUTATIONS[draw(st.sampled_from(sorted(PHASE_3_MUTATIONS)))](draw, request, ctx)
    free_groups = frozenset(_GROUPS) - phase3.groups
    name = draw(st.sampled_from(sorted(PHASE_12_MUTATIONS)))
    mutation = PHASE_12_MUTATIONS[name](draw, request, ctx, free_groups)
    assume(mutation is not None)
    assert mutation is not None
    return InvalidCase(
        ctx.evaluated_at,
        request,
        mutation.errors,
        f"{mutation.description}; suppressed: {phase3.description}",
    )
