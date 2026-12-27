"""Contract-conformance harness for ``contracts/openapi.yaml`` (Agent 5).

Reusable by the API tests (wave 2) on live response bodies. It provides:

* Draft 2020-12 validators for the component schemas, with
  - ECMA-262 ``pattern`` semantics: ``$`` matches only at the end of input (Python's ``$``
    also matches before a trailing newline, so ``"350\\n"`` would pass), ASCII ``\\d``;
  - strict JSON integers: ``3.0`` and ``true`` are not integers (jsonschema accepts ``3.0``);
  - checked ``date`` and ``date-time`` formats (jsonschema skips ``date-time`` silently when
    the optional rfc3339 package is absent).
* ``assert_conforms_*`` functions that add the normative rules JSON Schema cannot express
  (testing doc §2, review Q-33): presented-range decimal places and step, range currencies,
  array orders, the ``Z`` timestamp form and the occupancy table.

It deliberately does not import the oracle: these rules are read from the contract and the
calculation spec, so a body can be checked without recomputing it.
"""

from __future__ import annotations

import datetime as dt
import re
from collections.abc import Iterator, Mapping, Sequence
from fractions import Fraction
from functools import cache
from typing import Any, Final

import yaml
from jsonschema import Draft202012Validator, FormatChecker, validators
from jsonschema.exceptions import ValidationError
from jsonschema.protocols import Validator

from tests.verification.fixture_data import OPENAPI_PATH

type JsonObject = dict[str, Any]

SCHEMA_NAMES: Final = ("EvaluationRequest", "EvaluationResult", "Problem", "ReferenceData")


# --------------------------------------------------------------------------- schema loading
@cache
def openapi_document() -> JsonObject:
    with OPENAPI_PATH.open(encoding="utf-8") as handle:
        document: JsonObject = yaml.safe_load(handle)
    return document


def ecma_regex(pattern: str) -> re.Pattern[str]:
    """Translate an ECMA-262 (non-unicode, non-multiline) pattern for Python ``re.search``.

    The only semantic differences that matter for this contract are ``$`` (end of input only)
    and the ASCII-only character classes; ``$`` outside a character class becomes ``\\Z``.
    """
    translated: list[str] = []
    in_class = False
    escaped = False
    for char in pattern:
        if escaped:
            translated.append(char)
            escaped = False
        elif char == "\\":
            translated.append(char)
            escaped = True
        elif in_class:
            translated.append(char)
            in_class = char != "]"
        elif char == "[":
            translated.append(char)
            in_class = True
        elif char == "$":
            translated.append(r"\Z")
        else:
            translated.append(char)
    return re.compile("".join(translated), re.ASCII)


def _ecma_pattern(
    validator: Validator, pattern: str, instance: object, schema: Mapping[str, Any]
) -> Iterator[ValidationError]:
    del schema, validator
    if isinstance(instance, str) and ecma_regex(pattern).search(instance) is None:
        yield ValidationError(f"{instance!r} does not match {pattern!r} (ECMA-262 semantics)")


def _is_strict_integer(checker: object, instance: object) -> bool:
    del checker
    return type(instance) is int


_STRICT_TYPES: Final = Draft202012Validator.TYPE_CHECKER.redefine("integer", _is_strict_integer)

_RFC3339_DATE: Final = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", re.ASCII)
_RFC3339_DATE_TIME: Final = re.compile(
    r"([0-9]{4}-[0-9]{2}-[0-9]{2})[Tt]([0-9]{2}):([0-9]{2}):([0-9]{2})(\.[0-9]+)?"
    r"([Zz]|[+-][0-9]{2}:[0-9]{2})",
    re.ASCII,
)

FORMAT_CHECKER: Final = FormatChecker(formats=())


@FORMAT_CHECKER.checks("date")
def _is_date(instance: object) -> bool:
    if not isinstance(instance, str):
        return True
    if _RFC3339_DATE.fullmatch(instance) is None:
        return False
    try:
        dt.date.fromisoformat(instance)
    except ValueError:
        return False
    return True


@FORMAT_CHECKER.checks("date-time")
def _is_date_time(instance: object) -> bool:
    if not isinstance(instance, str):
        return True
    match = _RFC3339_DATE_TIME.fullmatch(instance)
    if match is None:
        return False
    date_part, hour, minute, second, _, offset = match.groups()
    if not _is_date(date_part) or int(hour) > 23 or int(minute) > 59 or int(second) > 60:
        return False
    if offset not in {"Z", "z"}:
        offset_hours, offset_minutes = offset[1:].split(":")
        if int(offset_hours) > 23 or int(offset_minutes) > 59:
            return False
    return True


ContractValidator: Final = validators.extend(  # type: ignore[no-untyped-call]
    Draft202012Validator, validators={"pattern": _ecma_pattern}, type_checker=_STRICT_TYPES
)


@cache
def schema_validator(name: str) -> Validator:
    """A validator for ``#/components/schemas/<name>`` with the contract semantics above."""
    components = openapi_document()["components"]
    if name not in components["schemas"]:
        raise KeyError(f"no component schema {name!r}")
    schema = {"$ref": f"#/components/schemas/{name}", "components": components}
    validator: Validator = ContractValidator(schema, format_checker=FORMAT_CHECKER)
    return validator


def schema_errors(name: str, instance: Any) -> list[str]:
    """Readable schema violations of ``instance`` against component ``name`` (empty = valid)."""
    return sorted(
        f"/{'/'.join(str(part) for part in error.absolute_path)}: {error.message}"
        for error in schema_validator(name).iter_errors(instance)
    )


def _assert_schema(name: str, instance: Any) -> None:
    errors = schema_errors(name, instance)
    assert not errors, f"{name} schema violations:\n" + "\n".join(errors)


# --------------------------------------------------------------------------- spec constants
# Read from calculation-spec §11.2 and §11.1 (written down independently of the oracle).
ASSUMPTION_ORDER: Final = (
    "cost_sharing_method",
    "advertised_price_per_passenger",
    "distance_as_provided",
    "energy_price_as_provided",
    "energy_price_date_unknown",
    "consumption_constant_conditions",
    "consumption_band",
    "route_speed_matched",
    "official_rating_may_understate",
    "real_world_gap_applied",
    "rating_already_adjusted",
    "ev_charging_losses_may_be_excluded",
)
LIMITATION_ORDER: Final = (
    "excludes_vehicle_operating_costs",
    "no_tolls_included",
    "no_currency_conversion",
)
WARNING_ORDER: Final = (
    "consumption_outside_typical_range",
    "official_rating_below_typical_range",
    "energy_price_stale",
    "energy_price_zero",
    "toll_on_route_not_included",
)
BASE_FACTORS: Final = {
    "consumption_measured": "high",
    "consumption_official_rating": "medium",
    "consumption_estimate": "low",
}
CAP_FACTORS: Final = {
    "consumption_outside_typical_range": "low",
    "energy_price_stale": "medium",
    "toll_not_included": "low",
}
CONFIDENCE_RANK: Final = {"low": 0, "medium": 1, "high": 2}
STEP_ORDER: Final = (
    "distance_to_km",
    "consumption_to_canonical",
    "route_rating",
    "real_world_adjustment",
    "energy_quantity",
    "energy_price_to_canonical",
    "energy_cost",
    "additional_expenses_total",
    "trip_expenses",
    "contribution_per_passenger",
    "consumption_band",
)
OPTIONAL_STEPS: Final = frozenset({"route_rating", "real_world_adjustment"})
PHASE_SHARES: Final = tuple(
    f"{phase}_share_percent" for phase in ("low", "medium", "high", "extra_high")
)
ALWAYS_ASSUMPTIONS: Final = frozenset(
    {
        "cost_sharing_method",
        "distance_as_provided",
        "energy_price_as_provided",
        "consumption_constant_conditions",
        "consumption_band",
    }
)
LIQUID_ENERGY_TYPES: Final = frozenset({"gasoline", "diesel", "lpg"})
OCCUPANT_COUNTS: Final = tuple(range(2, 9))
EVALUATED_AT_FORM: Final = re.compile(
    r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z", re.ASCII
)


# --------------------------------------------------------------------------- string helpers
def decimal_places(text: str) -> int:
    _, _, fraction_digits = text.partition(".")
    return len(fraction_digits)


def decimal_value(text: str) -> Fraction:
    """Exact value of a contract decimal string (already schema-checked)."""
    negative = text.startswith("-")
    whole, _, fraction_digits = text.lstrip("-").partition(".")
    value = Fraction(int(whole + fraction_digits), 10 ** len(fraction_digits))
    return -value if negative else value


def step_exponent(step_text: str) -> int:
    """``k`` such that the step equals ``10**k``; fails if the step is not a power of ten."""
    value = decimal_value(step_text)
    exponent = 0
    while Fraction(10) ** exponent > value:
        exponent -= 1
    while Fraction(10) ** exponent < value:
        exponent += 1
    assert Fraction(10) ** exponent == value, f"step {step_text!r} is not a power of ten"
    return exponent


def expected_divisor(occupant_count: int, method: str) -> int:
    return occupant_count if method == "equal_including_driver" else occupant_count - 1


def _codes(notes: Sequence[JsonObject]) -> list[str]:
    return [note["code"] for note in notes]


def _assert_ordered(codes: Sequence[str], order: Sequence[str], what: str) -> None:
    assert len(set(codes)) == len(codes), f"duplicate {what} codes: {codes}"
    positions = [order.index(code) for code in codes]
    assert positions == sorted(positions), f"{what} not in calculation-spec §11.2 order: {codes}"


# --------------------------------------------------------------------------- non-schema rules
def _assert_presented_range(
    name: str, presented: JsonObject, currency: str, minor_units: int
) -> None:
    assert presented["currency"] == currency, (
        f"{name}: currency {presented['currency']} != {currency}"
    )
    exponent = step_exponent(presented["step"])
    places = max(0, -exponent)
    for key in ("low", "point", "high", "step"):
        assert decimal_places(presented[key]) == places, (
            f"{name}.{key} = {presented[key]!r} must have exactly {places} decimal places"
        )
    step = Fraction(10) ** exponent
    low, point, high = (decimal_value(presented[key]) for key in ("low", "point", "high"))
    assert low <= point <= high, f"{name}: low <= point <= high violated"
    for key, value in (("low", low), ("point", point), ("high", high)):
        assert (value / step).denominator == 1, f"{name}.{key} is not a multiple of the step"
    assert exponent >= -minor_units, f"{name}: step finer than the currency minor unit"
    if high == 0:
        assert exponent == -minor_units, f"{name}: zero range must use the minor-unit step"
    elif exponent > -minor_units:
        # step = 10^(e-1) with 10^e <= exact high < 10^(e+1); presented high = ceil(high/step)*step.
        assert 10 * step <= high <= 100 * step, f"{name}: step {step} inconsistent with high {high}"
    else:
        assert high <= 100 * step, f"{name}: minor-unit step used although high is large"


def _assert_money_places(name: str, amount: str, minor_units: int) -> None:
    assert decimal_places(amount) == minor_units, (
        f"{name} = {amount!r} must have exactly {minor_units} decimal places (currency minor units)"
    )


def assert_conforms_evaluation_result(body: JsonObject) -> None:
    """Schema plus every testing-doc §2 rule for an ``EvaluationResult`` body."""
    _assert_schema("EvaluationResult", body)
    currency = body["currency"]
    inputs = body["inputs_used"]
    calculation = body["calculation"]
    estimate = body["estimate"]

    # evaluated_at: Z form, whole seconds, a real instant.
    assert EVALUATED_AT_FORM.fullmatch(body["evaluated_at"]), body["evaluated_at"]
    dt.datetime.fromisoformat(body["evaluated_at"].replace("Z", "+00:00"))

    # The estimate currency is the energy-price currency; every detail money value uses it.
    assert inputs["energy_price"]["currency"] == currency
    minor_units = decimal_places(calculation["energy_cost"]["amount"])
    assert minor_units <= 3, "ISO 4217 minor units are 0..3"
    for key in (
        "energy_cost",
        "additional_expenses_total",
        "trip_expenses",
        "suggested_contribution_per_passenger",
    ):
        assert calculation[key]["currency"] == currency, key
        _assert_money_places(f"calculation.{key}", calculation[key]["amount"], minor_units)
    assert calculation["energy_price_canonical"]["currency"] == currency
    assert decimal_places(calculation["energy_price_canonical"]["amount"]) == 6
    for key in (
        "distance",
        "consumption_canonical",
        "energy_quantity",
        "energy_quantity_in_price_unit",
    ):
        assert decimal_places(calculation[key]["value"]) == 2, key

    # Canonical units follow the energy type.
    liquid = inputs["energy_type"] in LIQUID_ENERGY_TYPES
    assert calculation["consumption_canonical"]["unit"] == (
        "l_per_100km" if liquid else "kwh_per_100km"
    )
    assert calculation["energy_quantity"]["unit"] == ("l" if liquid else "kwh")
    assert calculation["energy_price_canonical"]["per_unit"] == ("l" if liquid else "kwh")
    assert (
        calculation["energy_quantity_in_price_unit"]["unit"] == inputs["energy_price"]["per_unit"]
    )

    # Steps: order, echoes and formats.
    steps = calculation["steps"]
    params = {step["formula_id"]: step["params"] for step in steps}
    assert [step["formula_id"] for step in steps] == [
        name for name in STEP_ORDER if name not in OPTIONAL_STEPS or name in params
    ]
    _assert_rating_steps(body, params)
    assert params["distance_to_km"]["input_value"] == inputs["distance"]["value"]
    assert params["distance_to_km"]["input_unit"] == inputs["distance"]["unit"]
    assert params["consumption_to_canonical"]["input_value"] == inputs["consumption"]["value"]
    assert params["consumption_to_canonical"]["input_unit"] == inputs["consumption"]["unit"]
    assert params["energy_price_to_canonical"]["input_amount"] == inputs["energy_price"]["amount"]
    assert (
        params["energy_price_to_canonical"]["input_per_unit"] == inputs["energy_price"]["per_unit"]
    )
    for formula_id, keys in (
        ("distance_to_km", ("distance_km",)),
        ("consumption_to_canonical", ("canonical_value",)),
        ("energy_quantity", ("distance_km", "consumption", "energy_quantity")),
        ("energy_cost", ("energy_quantity",)),
    ):
        for key in keys:
            assert decimal_places(params[formula_id][key]) == 2, f"{formula_id}.{key}"
    for formula_id, key in (
        ("energy_price_to_canonical", "canonical_amount"),
        ("energy_cost", "unit_price"),
    ):
        assert decimal_places(params[formula_id][key]) == 6, f"{formula_id}.{key}"
    for formula_id, money_keys in (
        ("energy_cost", ("energy_cost",)),
        ("additional_expenses_total", ("total",)),
        ("trip_expenses", ("energy_cost", "additional_expenses_total", "trip_expenses")),
        ("contribution_per_passenger", ("trip_expenses", "contribution")),
    ):
        assert params[formula_id]["currency"] == currency, formula_id
        for money_key in money_keys:
            _assert_money_places(
                f"steps.{formula_id}.{money_key}", params[formula_id][money_key], minor_units
            )
    assert params["energy_price_to_canonical"]["currency"] == currency
    assert params["additional_expenses_total"]["item_count"] == str(
        len(inputs["additional_expenses"])
    )

    # Occupancy: divisor semantics (§7) and the 2..8 table (§8).
    occupancy = inputs["occupancy"]
    method = occupancy["cost_sharing_method"]
    divisor = expected_divisor(occupancy["occupant_count"], method)
    assert occupancy["cost_sharing_divisor"] == divisor
    assert params["contribution_per_passenger"]["divisor"] == str(divisor)
    rows = estimate["contribution_by_occupant_count"]
    assert [row["occupant_count"] for row in rows] == list(OCCUPANT_COUNTS)
    for row in rows:
        assert row["cost_sharing_divisor"] == expected_divisor(row["occupant_count"], method)
    own_row = rows[OCCUPANT_COUNTS.index(occupancy["occupant_count"])]
    assert own_row["suggested_contribution"] == estimate["suggested_contribution"]

    # Presented ranges (§9.2).
    for name in ("energy_cost", "trip_expenses", "suggested_contribution"):
        _assert_presented_range(f"estimate.{name}", estimate[name], currency, minor_units)
    for row in rows:
        _assert_presented_range(
            f"estimate.contribution_by_occupant_count[{row['occupant_count']}]",
            row["suggested_contribution"],
            currency,
            minor_units,
        )
    band = params["consumption_band"]
    basis = inputs["consumption_basis"]
    assert band["basis"] == basis
    assert estimate["range_basis"] == {"source": "consumption_basis", **band}

    _assert_comparison(body, minor_units)
    _assert_confidence(body["confidence"], basis)
    _assert_notes(body, divisor, band)


def _assert_rating_steps(body: JsonObject, params: Mapping[str, JsonObject]) -> None:
    """§5.8: each correction starts from the previous figure and the last one is what is used."""
    inputs = body["inputs_used"]
    rating = inputs.get("official_rating")
    figure = params["consumption_to_canonical"]["canonical_value"]
    matched = rating is not None and "phases" in rating and "speed_profile" in inputs
    assert ("route_rating" in params) == matched
    if matched:
        route = params["route_rating"]
        assert route["rated_value"] == figure
        assert all(decimal_places(route[key]) == 1 for key in PHASE_SHARES)
        total = sum((decimal_value(route[key]) for key in PHASE_SHARES), Fraction(0))
        assert abs(total - 100) <= Fraction(1, 5)
        figure = route["route_value"]
    if "real_world_adjustment" in params:
        gap = params["real_world_adjustment"]
        assert rating is not None
        assert gap["cycle"] == rating["cycle"] == "wltp"
        assert gap["input_value"] == figure
        assert decimal_value(gap["gap_percent"]) > 0
        figure = gap["adjusted_value"]
    assert decimal_places(figure) == 2
    assert body["calculation"]["consumption_canonical"]["value"] == figure


def _assert_scale(comparison: JsonObject, presented: JsonObject) -> None:
    """§10.4: drawing positions in range order, with the largest value at 80 %."""
    amount = decimal_value(comparison["advertised_price"]["amount"])
    everything_zero = amount == 0 and decimal_value(presented["high"]) == 0
    assert ("scale" in comparison) == (not everything_zero)
    if everything_zero:
        return
    scale = {key: decimal_value(text) for key, text in comparison["scale"].items()}
    assert all(decimal_places(text) == 1 for text in comparison["scale"].values())
    assert 0 <= scale["low_percent"] <= scale["point_percent"] <= scale["high_percent"]
    assert 80 in {scale["high_percent"], scale["advertised_percent"]}
    assert all(value <= 80 for value in scale.values())


def _assert_comparison(body: JsonObject, minor_units: int) -> None:
    comparison = body["comparison"]
    advertised = body["inputs_used"].get("advertised_price")
    status = comparison["status"]
    if advertised is None:
        assert status == "not_requested"
        return
    assert comparison["advertised_price"] == advertised
    if advertised["currency"] != body["currency"]:
        assert status == "not_comparable"
        return
    assert status == "compared"
    difference = comparison["difference_from_point"]
    assert difference["currency"] == body["currency"]
    _assert_money_places("comparison.difference_from_point", difference["amount"], minor_units)
    presented = body["estimate"]["suggested_contribution"]
    amount = decimal_value(advertised["amount"])
    if amount < decimal_value(presented["low"]):
        expected_position = "below_range"
    elif amount > decimal_value(presented["high"]):
        expected_position = "above_range"
    else:
        expected_position = "within_range"
    assert comparison["position"] == expected_position, (
        "position disagrees with the presented range"
    )
    _assert_scale(comparison, presented)


def _assert_confidence(confidence: JsonObject, basis: str) -> None:
    factors = confidence["factors"]
    assert factors[0] == f"consumption_{basis}", "base factor must come first"
    caps = factors[1:]
    assert all(cap in CAP_FACTORS for cap in caps), caps
    _assert_ordered(caps, tuple(CAP_FACTORS), "confidence factor")
    level = min(
        [BASE_FACTORS[factors[0]], *(CAP_FACTORS[cap] for cap in caps)],
        key=CONFIDENCE_RANK.__getitem__,
    )
    assert confidence["level"] == level, f"level {confidence['level']} != min of factors ({level})"


def _assert_notes(body: JsonObject, divisor: int, band: JsonObject) -> None:
    inputs = body["inputs_used"]
    assumptions = _codes(body["assumptions"])
    limitations = _codes(body["limitations"])
    warnings = _codes(body["warnings"])
    _assert_ordered(assumptions, ASSUMPTION_ORDER, "assumption")
    _assert_ordered(limitations, LIMITATION_ORDER, "limitation")
    _assert_ordered(warnings, WARNING_ORDER, "warning")

    assert set(assumptions) >= ALWAYS_ASSUMPTIONS
    by_code = {note["code"]: note for note in body["assumptions"]}
    assert by_code["cost_sharing_method"]["params"] == {
        "method": inputs["occupancy"]["cost_sharing_method"],
        "divisor": str(divisor),
    }
    assert by_code["consumption_band"]["params"] == band
    assert ("advertised_price_per_passenger" in assumptions) == ("advertised_price" in inputs)
    assert ("energy_price_date_unknown" in assumptions) == (
        "observed_on" not in inputs["energy_price"]
    )
    rating_notes = {
        "official_rating_may_understate",
        "real_world_gap_applied",
        "rating_already_adjusted",
    } & set(assumptions)
    assert len(rating_notes) == (inputs["consumption_basis"] == "official_rating")
    steps = {step["formula_id"]: step["params"] for step in body["calculation"]["steps"]}
    assert ("route_speed_matched" in assumptions) == ("route_rating" in steps)
    assert ("real_world_gap_applied" in assumptions) == ("real_world_adjustment" in steps)
    if "real_world_adjustment" in steps:
        assert by_code["real_world_gap_applied"]["params"] == {
            "gap_percent": steps["real_world_adjustment"]["gap_percent"]
        }
    assert ("ev_charging_losses_may_be_excluded" in assumptions) == (
        inputs["energy_type"] == "electricity"
    )

    assert limitations[0] == "excludes_vehicle_operating_costs"
    has_toll = any(expense["kind"] == "toll" for expense in inputs["additional_expenses"])
    assert ("no_tolls_included" in limitations) == (not has_toll)
    assert ("no_currency_conversion" in limitations) == (
        body["comparison"]["status"] == "not_comparable"
    )
    for note in body["limitations"]:
        if note["code"] == "no_currency_conversion":
            assert note["params"] == {
                "estimate_currency": body["currency"],
                "advertised_currency": inputs["advertised_price"]["currency"],
            }

    assert not {"consumption_outside_typical_range", "official_rating_below_typical_range"} <= set(
        warnings
    ), "the two typical-range warnings are mutually exclusive"
    factors = body["confidence"]["factors"]
    assert ("consumption_outside_typical_range" in warnings) == (
        "consumption_outside_typical_range" in factors
    )
    assert ("energy_price_stale" in warnings) == ("energy_price_stale" in factors)
    toll_missing = inputs.get("has_toll") is True and not has_toll
    assert ("toll_on_route_not_included" in warnings) == toll_missing
    assert ("toll_not_included" in factors) == toll_missing
    assert ("energy_price_zero" in warnings) == (
        decimal_value(inputs["energy_price"]["amount"]) == 0
    )
    for note in body["warnings"]:
        if note["code"] in {
            "consumption_outside_typical_range",
            "official_rating_below_typical_range",
        }:
            note_params = note["params"]
            assert note_params["unit"] == inputs["consumption"]["unit"]
            assert decimal_places(note_params["typical_min"]) == 2
            assert decimal_places(note_params["typical_max"]) == 2
            assert decimal_value(note_params["typical_min"]) < decimal_value(
                note_params["typical_max"]
            )
        if note["code"] == "official_rating_below_typical_range":
            assert inputs["energy_type"] in LIQUID_ENERGY_TYPES
            assert inputs["consumption_basis"] == "official_rating"
        if note["code"] == "energy_price_stale":
            assert note["params"]["observed_on"] == inputs["energy_price"]["observed_on"]
            assert int(note["params"]["age_days"]) > 31


def assert_conforms_problem(body: JsonObject, *, status: int) -> None:
    """``Problem`` schema plus: HTTP status echoed; validation errors unique per pointer."""
    _assert_schema("Problem", body)
    assert body["status"] == status
    if body["code"] == "validation_failed":
        assert status == 422
        errors = body.get("errors")
        assert errors, "validation_failed must list errors"
        pointers = [error["pointer"] for error in errors]
        assert len(set(pointers)) == len(pointers), "at most one error per pointer (§5.4)"
        for pointer in pointers:
            assert pointer == "" or pointer.startswith("/"), f"not an RFC 6901 pointer: {pointer!r}"


def assert_conforms_reference_data(body: JsonObject) -> None:
    """``ReferenceData`` schema plus the 2-dp bound format and the documented orders."""
    _assert_schema("ReferenceData", body)
    for row in body["consumption_units"]:
        for key in ("hard_min", "hard_max", "typical_min", "typical_max"):
            assert decimal_places(row[key]) == 2, f"{row['unit']}.{key}"
        hard_min, typical_min, typical_max, hard_max = (
            decimal_value(row[key])
            for key in ("hard_min", "typical_min", "typical_max", "hard_max")
        )
        assert hard_min <= typical_min < typical_max <= hard_max, row["unit"]
    codes = [currency["code"] for currency in body["currencies"]]
    assert len(set(codes)) == len(codes), "duplicate currency codes"
    bounds = body["bounds"]
    assert 1 <= bounds["occupant_count_min"] <= bounds["occupant_count_max"]
    assert [basis["basis"] for basis in body["consumption_bases"]] == [
        "measured",
        "official_rating",
        "estimate",
    ]


def assert_request_schema_valid(request: Any) -> None:
    _assert_schema("EvaluationRequest", request)
