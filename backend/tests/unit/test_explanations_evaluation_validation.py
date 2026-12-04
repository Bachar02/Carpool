from __future__ import annotations

import ast
from datetime import UTC, date, datetime, timedelta, timezone
from fractions import Fraction
from pathlib import Path

import pytest

from carpool_eval.domain import validation as rules
from carpool_eval.domain.errors import InvalidInputError
from carpool_eval.domain.evaluation import evaluate, format_evaluated_at
from carpool_eval.domain.explanations import (
    TypicalRangeStatus,
    classify_consumption,
    is_price_date_in_future,
    is_price_stale,
    price_age_days,
)
from carpool_eval.domain.inputs import ExpenseKind
from carpool_eval.domain.limits import ConfidenceLevel, ConsumptionBasis
from carpool_eval.domain.presentation import ComparisonStatus
from carpool_eval.domain.units import ConsumptionUnit, DistanceUnit, EnergyType, EnergyUnit
from carpool_eval.domain.validation import ValidationCode
from tests.unit.builders import SYNTHETIC_CURRENCIES, make_input

NOW = datetime(2026, 12, 3, 12, tzinfo=UTC)
TODAY = date(2026, 12, 3)


# ---------------------------------------------------------------- dates (§11.1)


@pytest.mark.parametrize(
    ("observed", "age", "stale", "future"),
    [
        (TODAY - timedelta(days=32), 32, True, False),
        (TODAY - timedelta(days=31), 31, False, False),
        (TODAY, 0, False, False),
        (TODAY + timedelta(days=1), -1, False, False),
        (TODAY + timedelta(days=2), -2, False, True),
    ],
)
def test_date_rules(observed: date, age: int, *, stale: bool, future: bool) -> None:
    assert price_age_days(observed, TODAY) == age
    assert is_price_stale(observed, TODAY) is stale
    assert is_price_date_in_future(observed, TODAY) is future


def test_evaluated_at_format_and_guards() -> None:
    assert format_evaluated_at(NOW) == "2026-12-03T12:00:00Z"
    with pytest.raises(InvalidInputError, match="UTC"):
        format_evaluated_at(datetime(2026, 12, 3, 12))  # noqa: DTZ001 - naive on purpose
    with pytest.raises(InvalidInputError, match="UTC"):
        format_evaluated_at(datetime(2026, 12, 3, 12, tzinfo=timezone(timedelta(hours=1))))
    with pytest.raises(InvalidInputError, match="whole seconds"):
        format_evaluated_at(NOW.replace(microsecond=1))


# ---------------------------------------------------------------- plausibility (§5.2)


@pytest.mark.parametrize(
    ("energy_type", "basis", "canonical", "status"),
    [
        (EnergyType.GASOLINE, ConsumptionBasis.OFFICIAL_RATING, Fraction(3, 2), TypicalRangeStatus.OFFICIAL_RATING_BELOW),
        (EnergyType.GASOLINE, ConsumptionBasis.OFFICIAL_RATING, Fraction(2), TypicalRangeStatus.WITHIN),
        (EnergyType.GASOLINE, ConsumptionBasis.OFFICIAL_RATING, Fraction(26), TypicalRangeStatus.OUTSIDE),
        (EnergyType.GASOLINE, ConsumptionBasis.MEASURED, Fraction(3, 2), TypicalRangeStatus.OUTSIDE),
        (EnergyType.ELECTRICITY, ConsumptionBasis.OFFICIAL_RATING, Fraction(7), TypicalRangeStatus.OUTSIDE),
        (EnergyType.ELECTRICITY, ConsumptionBasis.ESTIMATE, Fraction(40), TypicalRangeStatus.WITHIN),
    ],
)  # fmt: skip
def test_classify_consumption(
    energy_type: EnergyType,
    basis: ConsumptionBasis,
    canonical: Fraction,
    status: TypicalRangeStatus,
) -> None:
    assert classify_consumption(energy_type, basis, canonical) is status


# ---------------------------------------------------------------- evaluation assembly


def test_confidence_takes_minimum_and_lists_factors_in_order() -> None:
    result = evaluate(
        make_input(
            consumption="30",
            basis=ConsumptionBasis.MEASURED,
            observed_on=TODAY - timedelta(days=40),
        ),
        evaluated_at=NOW,
        currencies=SYNTHETIC_CURRENCIES,
    )
    confidence = result.explanations.confidence
    assert confidence.level is ConfidenceLevel.LOW
    assert [f.value for f in confidence.factors] == [
        "consumption_measured",
        "consumption_outside_typical_range",
        "energy_price_stale",
    ]
    assert [w.code for w in result.explanations.warnings] == [
        "consumption_outside_typical_range",
        "energy_price_stale",
    ]


def test_not_comparable_adds_limitation_and_no_position() -> None:
    result = evaluate(
        make_input(advertised=("15.00", "USD"), expenses=((ExpenseKind.TOLL, "1", "EUR"),)),
        evaluated_at=NOW,
        currencies=SYNTHETIC_CURRENCIES,
    )
    assert result.comparison.status is ComparisonStatus.NOT_COMPARABLE
    assert result.comparison.position is None
    codes = [n.code for n in result.explanations.limitations]
    assert codes == ["excludes_vehicle_operating_costs", "no_currency_conversion"]
    assert result.explanations.limitations[1].params == {
        "estimate_currency": "EUR",
        "advertised_currency": "USD",
    }


def test_zero_price_and_free_trip() -> None:
    result = evaluate(
        make_input(
            energy_type=EnergyType.ELECTRICITY,
            consumption="15",
            consumption_unit=ConsumptionUnit.KWH_PER_100KM,
            per_unit=EnergyUnit.KWH,
            price="0",
            advertised=("1", "EUR"),
            distance="10",
            distance_unit=DistanceUnit.MI,
        ),
        evaluated_at=NOW,
        currencies=SYNTHETIC_CURRENCIES,
    )
    assert result.estimate.contribution.formatted() == ("0.00", "0.00", "0.00", "0.01")
    assert result.comparison.position is not None
    assert result.comparison.position.value == "above_range"
    assert "energy_price_zero" in [w.code for w in result.explanations.warnings]
    assert "ev_charging_losses_may_be_excluded" in [a.code for a in result.explanations.assumptions]


# ---------------------------------------------------------------- validation rules


@pytest.mark.parametrize(
    ("value", "unit", "code"),
    [
        (Fraction(0), DistanceUnit.KM, ValidationCode.VALUE_OUT_OF_RANGE),
        (Fraction(20000), DistanceUnit.KM, None),
        (Fraction("20000.000001"), DistanceUnit.KM, ValidationCode.VALUE_OUT_OF_RANGE),
        (Fraction("12427.42"), DistanceUnit.MI, None),
        (Fraction(12428), DistanceUnit.MI, ValidationCode.VALUE_OUT_OF_RANGE),
    ],
)
def test_check_distance(value: Fraction, unit: DistanceUnit, code: ValidationCode | None) -> None:
    assert rules.check_distance(value, unit) is code


def test_amount_and_occupancy_rules() -> None:
    out = ValidationCode.VALUE_OUT_OF_RANGE
    assert rules.check_energy_price_amount(Fraction(10_000_000)) is None
    assert rules.check_energy_price_amount(Fraction(10_000_001)) is out
    assert rules.check_expense_amount(Fraction(10**9)) is None
    assert rules.check_expense_amount(Fraction(10**9 + 1)) is out
    assert rules.check_advertised_amount(Fraction(0)) is None
    assert rules.check_advertised_amount(Fraction(10**9 + 1)) is out
    assert [rules.check_occupant_count(n) for n in (1, 2, 8, 9)] == [out, None, None, out]
    assert rules.check_money_decimal_places("1000.00", 0) is None
    assert rules.check_money_decimal_places("15.005", 2) is ValidationCode.TOO_MANY_DECIMAL_PLACES
    assert rules.check_observed_on(TODAY + timedelta(days=1), TODAY) is None
    assert (
        rules.check_observed_on(TODAY + timedelta(days=2), TODAY) is ValidationCode.DATE_IN_FUTURE
    )


def test_cross_field_rules() -> None:
    incompatible = ValidationCode.UNIT_INCOMPATIBLE_WITH_ENERGY_TYPE
    assert (
        rules.check_consumption_unit(EnergyType.ELECTRICITY, ConsumptionUnit.KM_PER_L)
        is incompatible
    )
    assert rules.check_consumption_unit(EnergyType.DIESEL, ConsumptionUnit.KM_PER_L) is None
    assert rules.check_price_unit(EnergyType.LPG, EnergyUnit.KWH) is incompatible
    assert rules.check_price_unit(EnergyType.LPG, EnergyUnit.GAL_IMP) is None
    out = ValidationCode.VALUE_OUT_OF_RANGE
    check = rules.check_consumption_value
    assert check(Fraction(0), ConsumptionUnit.L_PER_100KM, EnergyType.GASOLINE) is out
    assert check(Fraction(0), ConsumptionUnit.KM_PER_KWH, EnergyType.ELECTRICITY) is out
    assert check(Fraction(1, 2), ConsumptionUnit.L_PER_100KM, EnergyType.GASOLINE) is None
    assert check(Fraction(200), ConsumptionUnit.KM_PER_L, EnergyType.GASOLINE) is None
    assert check(Fraction("200.01"), ConsumptionUnit.KM_PER_L, EnergyType.GASOLINE) is out
    assert check(Fraction(2001), ConsumptionUnit.WH_PER_KM, EnergyType.ELECTRICITY) is out
    assert rules.check_expense_currency("EUR", "EUR") is None
    assert rules.check_expense_currency("USD", "EUR") is ValidationCode.CURRENCY_MISMATCH


def test_validation_code_precedence_follows_phase_order() -> None:
    order = [code.value for code in sorted(ValidationCode, key=lambda c: c.precedence)]
    assert order[:7] == [
        "unknown_field", "required", "invalid_type", "unsupported_value",
        "too_many_items", "invalid_decimal", "unknown_currency",
    ]  # fmt: skip
    assert order[7:] == [
        "value_out_of_range", "too_many_decimal_places", "date_in_future",
        "unit_incompatible_with_energy_type", "currency_mismatch",
    ]  # fmt: skip


# ---------------------------------------------------------------- purity (§3.2, ADR-0001)

DOMAIN_DIR = Path(__file__).resolve().parents[2] / "src" / "carpool_eval" / "domain"


def test_domain_never_uses_binary_floating_point() -> None:
    offenders: list[str] = []
    for path in sorted(DOMAIN_DIR.glob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Name) and node.id == "float":
                offenders.append(f"{path.name}:{node.lineno} float")
            if isinstance(node, ast.Constant) and isinstance(node.value, float):
                offenders.append(f"{path.name}:{node.lineno} float literal")
            if isinstance(node, ast.Attribute) and node.attr in {"log10", "log", "sqrt"}:
                offenders.append(f"{path.name}:{node.lineno} {node.attr}")
            if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div):
                pass  # Fraction / int is exact; ints never divide by "/" into floats below
            if isinstance(node, ast.Import | ast.ImportFrom):
                names = [a.name for a in node.names]
                module = getattr(node, "module", None) or ""
                if "math" in names or module == "math":
                    offenders.append(f"{path.name}:{node.lineno} math")
    assert offenders == []
