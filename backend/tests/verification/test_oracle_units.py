"""Deterministic checks of the oracle's primitives, and of its independence from the domain."""

from __future__ import annotations

import ast
import copy
from fractions import Fraction
from pathlib import Path

import pytest

from tests.verification import oracle as spec
from tests.verification.fixture_data import FIXTURE_MINOR_UNITS, evaluation_fixtures

VERIFICATION_DIR = Path(__file__).resolve().parent
CONTRACT_DIR = VERIFICATION_DIR.parent / "contract"


# Black-box API test modules may use the composition seam and nothing else (wave 2 brief).
BLACK_BOX_MODULES = frozenset(
    {
        "test_differential_api.py",
        "test_api_adversarial.py",
        "test_api_adversarial_wave3.py",
        "test_api_adversarial_wave4.py",
        # Route-first review: checks startup configuration through the same seam.
        "test_lookups_route_first_review.py",
        # Prediction review: black box over HTTP, figures recomputed from the artifact.
        "test_prediction_review.py",
        # M4a re-review of the prediction fixes: black box over HTTP.
        "test_prediction_rereview.py",
        # M4a security and privacy review: black box over HTTP.
        "test_security_m4a.py",
    }
)
SEAM_MODULES = frozenset({"carpool_eval.main", "carpool_eval.config"})


TESTS_ROOT = VERIFICATION_DIR.parent


def _imported_modules(path: Path) -> list[str]:
    """Absolute names of the modules a file imports; ``from a import b`` gives ``a`` and
    ``a.b`` (``b`` may be a submodule). Relative imports are resolved against the file."""
    package = ".".join(("tests", *path.relative_to(TESTS_ROOT).parent.parts))
    modules: list[str] = []
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            modules += [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            base = node.module or ""
            if node.level:
                parent = package.split(".")[: len(package.split(".")) - node.level + 1]
                base = ".".join([*parent, *([base] if base else [])])
            modules.append(base)
            modules += [f"{base}.{alias.name}" for alias in node.names]
    return modules


def _test_module_file(module: str) -> Path | None:
    """The file of a ``tests.*`` module, or ``None`` (not a test module, or a name inside one)."""
    parts = module.split(".")
    if parts[0] != "tests":
        return None
    base = TESTS_ROOT.joinpath(*parts[1:])
    for candidate in (base.with_suffix(".py"), base / "__init__.py"):
        if candidate.is_file():
            return candidate
    return None


def _application_imports(path: Path) -> list[str]:
    """``carpool_eval`` modules imported by a file directly or through any ``tests.*`` helper it
    imports, however indirectly (review PR-14)."""
    seen: set[Path] = set()
    pending = [path]
    found: list[str] = []
    while pending:
        current = pending.pop()
        if current in seen:
            continue
        seen.add(current)
        for module in _imported_modules(current):
            if module.split(".")[0] == "carpool_eval":
                found.append(module)
            elif (helper := _test_module_file(module)) is not None:
                pending.append(helper)
    return found


@pytest.mark.parametrize(
    "path",
    sorted(VERIFICATION_DIR.glob("*.py")) + sorted(CONTRACT_DIR.glob("*.py")),
    ids=lambda path: path.name,
)
def test_verification_code_never_imports_the_application(path: Path) -> None:
    application = _application_imports(path)
    if path.name in BLACK_BOX_MODULES:
        # `from carpool_eval.main import create_app` also yields `carpool_eval.main.create_app`.
        modules = {m for m in application if m not in SEAM_MODULES and not _is_seam_name(m)}
        assert modules == set(), (path.name, sorted(modules))
    else:
        assert application == [], (path.name, application)


def _is_seam_name(module: str) -> bool:
    return module.rpartition(".")[0] in SEAM_MODULES


def test_independence_check_follows_indirect_imports() -> None:
    # The route-first review module reaches the application through tests.api.lookup_support.
    reached = _application_imports(VERIFICATION_DIR / "test_lookups_route_first_review.py")
    assert "carpool_eval.main" in reached
    assert all(m.split(".")[0] == "carpool_eval" for m in reached)
    assert _test_module_file("tests.api.lookup_support") == TESTS_ROOT / "api" / "lookup_support.py"
    assert _test_module_file("tests.api.lookup_support.make_client") is None
    assert _test_module_file("carpool_eval.main") is None


def test_oracle_has_no_binary_floating_point() -> None:
    tree = ast.parse((VERIFICATION_DIR / "oracle.py").read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        assert not (isinstance(node, ast.Constant) and isinstance(node.value, float))
        assert not (isinstance(node, ast.Name) and node.id in {"float", "Decimal"})
        assert not (isinstance(node, ast.alias) and node.name in {"decimal", "math"})


@pytest.mark.parametrize(
    ("value", "places", "expected"),
    [
        (Fraction(-4, 1000), 2, "0.00"),
        (Fraction(-5, 1000), 2, "-0.01"),
        (Fraction(5, 1000), 2, "0.01"),
        (Fraction(4999, 1000000), 2, "0.00"),
        (Fraction(0), 0, "0"),
        (Fraction(1, 2), 0, "1"),
        (Fraction(-1, 2), 0, "-1"),
        (Fraction(1, 3), 6, "0.333333"),
        (Fraction(2, 3), 6, "0.666667"),
        (Fraction(10**12 - 1), 2, "999999999999.00"),
        (Fraction(1781, 1000), 3, "1.781"),
    ],
)
def test_format_fixed_rounds_half_away_from_zero(
    value: Fraction, places: int, expected: str
) -> None:
    assert spec.format_fixed(value, places) == expected


@pytest.mark.parametrize(
    ("value", "exponent"),
    [
        (Fraction(1), 0),
        (Fraction(10), 1),
        (Fraction(999, 100), 0),
        (Fraction(1, 10), -1),
        (Fraction(99, 1000), -2),
        (Fraction(10**11), 11),
    ],
)
def test_decade_exponent_is_exact_at_powers_of_ten(value: Fraction, exponent: int) -> None:
    assert spec.decade_exponent(value) == exponent


def test_present_zero_range_uses_minor_unit_step() -> None:
    zero = spec.ExactRange(Fraction(0), Fraction(0), Fraction(0))
    assert spec.present(zero, 2).as_json("EUR") == {
        "low": "0.00",
        "point": "0.00",
        "high": "0.00",
        "step": "0.01",
        "currency": "EUR",
    }
    assert spec.present(zero, 0).as_json("JPY")["step"] == "1"


def test_present_on_decade_edge_keeps_three_figures() -> None:
    # high exactly 10: e = 1, step 1 -> "10" (spec §9.2 note); just below: step 0.1.
    on_edge = spec.present(spec.ExactRange(Fraction(8), Fraction(9), Fraction(10)), 2)
    assert on_edge.as_json("EUR") == {
        "low": "8",
        "point": "9",
        "high": "10",
        "step": "1",
        "currency": "EUR",
    }
    below = spec.present(spec.ExactRange(Fraction(8), Fraction(9), Fraction(999, 100)), 2)
    assert below.as_json("EUR")["high"] == "10.0"
    assert below.as_json("EUR")["step"] == "0.1"


def test_e19_high_is_exactly_seven_point_five() -> None:
    # spec §15 hand-check: an inexact intermediate would round 7.5000...01 up to 7.6.
    fixture = next(f for f in evaluation_fixtures() if f.fixture_id == "E19")
    result = spec.evaluate(
        fixture.request, evaluated_at=fixture.evaluated_at, minor_units=FIXTURE_MINOR_UNITS
    )
    assert result.figures.contribution_range.high == Fraction(15, 2)
    assert result.body["comparison"]["position"] == "above_range"


def test_inward_bounds_match_limits_register() -> None:
    # spec §5.6 L3 (mpg_us 9.41-117.60) and L4 (mi_per_kwh 0.32-62.13).
    low, high = sorted(
        spec.consumption_from_canonical(bound, "mpg_us") for bound in spec.LIQUID_TYPICAL_RANGE
    )
    assert (spec.format_inward(low, round_up=True), spec.format_inward(high, round_up=False)) == (
        "9.41",
        "117.60",
    )
    low, high = sorted(
        spec.consumption_from_canonical(bound, "mi_per_kwh") for bound in spec.ELECTRIC_HARD_RANGE
    )
    assert (spec.format_inward(low, round_up=True), spec.format_inward(high, round_up=False)) == (
        "0.32",
        "62.13",
    )


def test_evaluated_at_is_truncated_and_in_z_form() -> None:
    fixture = next(f for f in evaluation_fixtures() if f.fixture_id == "E28")
    late = fixture.evaluated_at.replace(microsecond=999_999)
    result = spec.evaluate(fixture.request, evaluated_at=late, minor_units=FIXTURE_MINOR_UNITS)
    assert result.body == fixture.expected  # 23:59:59.999999 stays on the same UTC date


def test_naive_evaluated_at_is_refused() -> None:
    fixture = evaluation_fixtures()[0]
    with pytest.raises(ValueError, match="timezone-aware"):
        spec.evaluate(
            fixture.request,
            evaluated_at=fixture.evaluated_at.replace(tzinfo=None),
            minor_units=FIXTURE_MINOR_UNITS,
        )


def test_non_object_body_is_malformed_not_422() -> None:
    fixture = evaluation_fixtures()[0]
    bodies: tuple[object, ...] = ([], "x", 1, None)
    for body in bodies:
        with pytest.raises(spec.OracleMalformedRequestError):
            spec.evaluate(body, evaluated_at=fixture.evaluated_at, minor_units=FIXTURE_MINOR_UNITS)


def test_unknown_field_pointer_is_rfc6901_escaped() -> None:
    fixture = next(f for f in evaluation_fixtures() if f.fixture_id == "E1")
    request = copy.deepcopy(fixture.request)
    request["trip"]["a/b~c"] = "x"
    with pytest.raises(spec.OracleValidationError) as raised:
        spec.evaluate(request, evaluated_at=fixture.evaluated_at, minor_units=FIXTURE_MINOR_UNITS)
    assert raised.value.errors == {("/trip/a~1b~0c", "unknown_field")}


def test_consumption_range_still_checked_when_only_price_unit_is_incompatible() -> None:
    # Oracle reading of §5.4 (finding Q-51): the consumption range depends on the energy type
    # and consumption unit, not on the price unit, so both phase-3 errors are reported.
    fixture = next(f for f in evaluation_fixtures() if f.fixture_id == "E1")
    request = copy.deepcopy(fixture.request)
    request["energy_price"]["per_unit"] = "kwh"
    request["vehicle"]["consumption"]["value"] = "0.4"
    with pytest.raises(spec.OracleValidationError) as raised:
        spec.evaluate(request, evaluated_at=fixture.evaluated_at, minor_units=FIXTURE_MINOR_UNITS)
    assert raised.value.errors == {
        ("/energy_price/per_unit", "unit_incompatible_with_energy_type"),
        ("/vehicle/consumption/value", "value_out_of_range"),
    }


def test_reference_data_bounds_are_accepted_by_validation() -> None:
    # Every displayed bound (inward-rounded) converts back inside its canonical range.
    reference = spec.build_reference_data(FIXTURE_MINOR_UNITS)
    for row in reference["consumption_units"]:
        unit = row["unit"]
        liquid = unit in spec.LIQUID_CONSUMPTION_UNITS
        hard = spec.LIQUID_HARD_RANGE if liquid else spec.ELECTRIC_HARD_RANGE
        typical = spec.LIQUID_TYPICAL_RANGE if liquid else spec.ELECTRIC_TYPICAL_RANGE
        for key, (low, high) in (
            ("hard_min", hard),
            ("hard_max", hard),
            ("typical_min", typical),
            ("typical_max", typical),
        ):
            canonical = spec.consumption_to_canonical(spec.parse_decimal(row[key]), unit)
            assert low <= canonical <= high, (unit, key)
