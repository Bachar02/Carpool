"""The pure prediction component and the artifact loader. Expected values are hand-computed
from the MOCK artifact of ``tests.prediction_support``."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from fractions import Fraction
from pathlib import Path
from typing import Any

import pytest

from carpool_eval.adapters import route_model
from carpool_eval.adapters.route_model import JsonRouteModel
from carpool_eval.config import DEFAULT_ROUTE_MODEL_PATH
from carpool_eval.domain.prediction import (
    InputName,
    InputOrigin,
    Limitation,
    Maturity,
    Powertrain,
    Prediction,
    PredictionInput,
    RatingCycle,
    RouteModel,
    TemperaturePoint,
    UnavailableReason,
    interval_for,
    predict,
    speed_factor,
    temperature_factor,
)
from carpool_eval.domain.units import ConsumptionUnit
from carpool_eval.ports.prediction import RouteModelError
from tests.prediction_support import artifact, write_artifact

# 93 km in one hour, WLTP 8 L/100 km: factor 0.75, 6 L/100 km, 5.58 L.
REQUEST = PredictionInput(
    powertrain=Powertrain.PETROL,
    consumption_value=Fraction(8),
    consumption_unit=ConsumptionUnit.L_PER_100KM,
    rating_cycle=RatingCycle.WLTP,
    distance_km=Fraction(93),
    duration_seconds=3600,
)
ALWAYS = (
    Limitation.EXPERIMENTAL_MODEL,
    Limitation.SINGLE_REGION_TRAINING_DATA,
    Limitation.NO_LIVE_TRAFFIC,
)


@pytest.fixture
def model(tmp_path: Path) -> RouteModel:
    return JsonRouteModel(write_artifact(tmp_path, artifact())).load()


def predicted(model: RouteModel, **changes: Any) -> Prediction:
    result = predict(replace(REQUEST, **changes), model)
    assert isinstance(result, Prediction)
    return result


def effects(result: Prediction) -> list[tuple[str, Fraction]]:
    return [(f.code.value, f.effect_percent) for f in result.factors]


def test_route_speed_only(model: RouteModel) -> None:
    result = predicted(model)
    assert result.consumption_l_per_100km == 6
    assert result.energy_l == Fraction("5.58")
    assert result.rated_l_per_100km == 8
    assert result.average_speed_kmh == 93
    assert effects(result) == [("route_speed", Fraction(-25))]
    assert result.range is not None
    assert (result.range.low, result.range.high) == (Fraction("5.4"), Fraction("6.6"))
    assert result.range.coverage_percent == 80
    assert result.limitations == (
        *ALWAYS,
        Limitation.TEMPERATURE_NOT_PROVIDED,
        Limitation.VEHICLE_SPECIFIC_BIAS_NOT_COVERED,
    )
    origins = dict(result.inputs)
    assert list(origins) == list(InputName)
    assert origins[InputName.ELEVATION] is InputOrigin.UNAVAILABLE
    assert origins[InputName.TEMPERATURE] is InputOrigin.UNAVAILABLE
    assert origins[InputName.TRAFFIC] is InputOrigin.UNAVAILABLE
    assert origins[InputName.VEHICLE_MASS] is InputOrigin.NOT_USED
    assert origins[InputName.OCCUPANTS] is InputOrigin.NOT_USED


def test_epa_reference_weights_city_and_highway(model: RouteModel) -> None:
    quadratic = replace(
        model.powertrains[Powertrain.PETROL], a=Fraction(0), b=Fraction(0), c=Fraction(1)
    )
    # 0.55 × 34.1² + 0.45 × 77.7² = 639.5455 + 2716.7805 = 3356.326
    assert speed_factor(quadratic, RatingCycle.EPA_LABEL, Fraction(50)) == Fraction(
        2500
    ) / Fraction("3356.326")


def test_inverse_rating_unit_is_converted_exactly(model: RouteModel) -> None:
    result = predicted(
        model, consumption_value=Fraction(30), consumption_unit=ConsumptionUnit.MPG_US
    )
    rated = Fraction("3.785411784") * 100 / (30 * Fraction("1.609344"))
    assert result.rated_l_per_100km == rated
    assert result.consumption_l_per_100km == rated * Fraction(3, 4)


@pytest.mark.parametrize(
    ("celsius", "factor", "outside"),
    [
        ("-20", "1.20", True),
        ("-10", "1.20", False),
        ("-5", "1.15", False),
        ("10", "1.05", False),
        ("20", "1", False),
        ("30", "1.05", False),
        ("31", "1.05", True),
    ],
)
def test_temperature_interpolation_and_clamping(
    model: RouteModel, celsius: str, factor: str, outside: bool
) -> None:
    result = predicted(model, temperature_c=Fraction(celsius))
    assert result.consumption_l_per_100km == 6 * Fraction(factor)
    assert effects(result)[1] == ("temperature", (Fraction(factor) - 1) * 100)
    assert (Limitation.TEMPERATURE_OUTSIDE_TRAINING_RANGE in result.limitations) is outside
    assert Limitation.TEMPERATURE_NOT_PROVIDED not in result.limitations
    assert dict(result.inputs)[InputName.TEMPERATURE] is InputOrigin.SUPPLIED


@pytest.mark.parametrize("celsius", [None, Fraction(-40)])
def test_flat_temperature_table_is_not_used(model: RouteModel, celsius: Fraction | None) -> None:
    flat = (
        TemperaturePoint(Fraction(-10), Fraction(1)),
        TemperaturePoint(Fraction(30), Fraction(1)),
    )
    petrol = replace(model.powertrains[Powertrain.PETROL], temperature=flat)
    result = predicted(
        replace(model, powertrains={Powertrain.PETROL: petrol}), temperature_c=celsius
    )
    assert result.consumption_l_per_100km == 6
    assert [code for code, _ in effects(result)] == ["route_speed"]
    assert dict(result.inputs)[InputName.TEMPERATURE] is InputOrigin.NOT_USED
    assert not {code for code in result.limitations if code.value.startswith("temperature")}


def test_single_point_temperature_table() -> None:
    points = (TemperaturePoint(Fraction(20), Fraction(1)),)
    assert temperature_factor(points, Fraction(20)) == (Fraction(1), False)


@pytest.mark.parametrize(
    ("distance", "seconds", "factor"),
    [
        ("93", 3600, Fraction(3, 4)),  # on the upper speed bound
        ("20", 3600, (Fraction(465, 20) + 10) / 20),  # on the lower speed bound
    ],
)
def test_speed_bounds_are_inside_the_model_range(
    model: RouteModel, distance: str, seconds: int, factor: Fraction
) -> None:
    result = predicted(model, distance_km=Fraction(distance), duration_seconds=seconds)
    assert result.consumption_l_per_100km == 8 * factor


@pytest.mark.parametrize(
    ("distance", "seconds"),
    [
        ("93", 3599),  # just faster than 93 km/h
        ("20", 3601),  # just slower than 20 km/h
        ("100.000001", 5400),  # just longer than the tested distance
    ],
)
def test_nothing_is_predicted_outside_the_model_range(
    model: RouteModel, distance: str, seconds: int
) -> None:
    request = replace(REQUEST, distance_km=Fraction(distance), duration_seconds=seconds)
    assert predict(request, model) is UnavailableReason.OUTSIDE_MODEL_RANGE


@pytest.mark.parametrize(
    ("distance", "low_ratio"), [("49.999", "0.8"), ("50", "0.9"), ("100", "0.9")]
)
def test_interval_selection(model: RouteModel, distance: str, low_ratio: str) -> None:
    result = predicted(model, distance_km=Fraction(distance), duration_seconds=5400)
    assert result.range is not None
    assert result.range.low == result.consumption_l_per_100km * Fraction(low_ratio)


@pytest.mark.parametrize(
    ("rated", "seconds"),
    [
        ("90", 16200),  # 20.7 km/h: factor above 1.6, over 100 L/100 km
        ("0.5", 3600),  # 93 km/h: factor 0.75, under 0.5 L/100 km
    ],
)
def test_a_figure_the_evaluator_would_reject_is_not_given(
    model: RouteModel, rated: str, seconds: int
) -> None:
    request = replace(REQUEST, consumption_value=Fraction(rated), duration_seconds=seconds)
    assert predict(request, model) is UnavailableReason.OUTSIDE_MODEL_RANGE


def test_no_measured_interval_omits_the_range(model: RouteModel) -> None:
    bare = replace(model.powertrains[Powertrain.PETROL], intervals=())
    assert predicted(replace(model, powertrains={Powertrain.PETROL: bare})).range is None
    assert interval_for((), Fraction(1)) is None


def test_elevation_is_accepted_but_never_changes_the_figure(model: RouteModel) -> None:
    flat = predicted(model)
    hilly = predicted(model, ascent_m=Fraction(800), descent_m=Fraction(0), occupant_count=4)
    assert hilly.consumption_l_per_100km == flat.consumption_l_per_100km
    assert hilly.factors == flat.factors
    origins = dict(hilly.inputs)
    assert origins[InputName.ELEVATION] is InputOrigin.NOT_USED
    assert origins[InputName.VEHICLE_MASS] is InputOrigin.NOT_USED


def test_validated_model_is_not_labelled_experimental(model: RouteModel) -> None:
    result = predicted(replace(model, maturity=Maturity.VALIDATED))
    assert Limitation.EXPERIMENTAL_MODEL not in result.limitations


@pytest.mark.parametrize(
    "powertrain",
    [Powertrain.DIESEL, Powertrain.LPG, Powertrain.ELECTRIC, Powertrain.PLUG_IN_HYBRID],
)
def test_unsupported_powertrain_comes_first(powertrain: Powertrain) -> None:
    request = replace(REQUEST, powertrain=powertrain, rating_cycle=RatingCycle.NONE)
    assert predict(request, None) is UnavailableReason.UNSUPPORTED_POWERTRAIN


def test_needs_official_rating_then_model(model: RouteModel) -> None:
    request = replace(REQUEST, rating_cycle=RatingCycle.NONE)
    assert predict(request, None) is UnavailableReason.NEEDS_OFFICIAL_RATING
    assert predict(REQUEST, None) is UnavailableReason.MODEL_NOT_AVAILABLE
    only_hybrid = {Powertrain.HYBRID: model.powertrains[Powertrain.HYBRID]}
    left_out = replace(model, powertrains=only_hybrid)
    assert predict(REQUEST, left_out) is UnavailableReason.UNSUPPORTED_POWERTRAIN
    # An omitted powertrain is unsupported whatever the rating says (PR-12).
    assert predict(request, left_out) is UnavailableReason.UNSUPPORTED_POWERTRAIN


# ---------------------------------------------------------------- loader

type Change = Callable[[dict[str, Any]], object]


def _petrol(**values: Any) -> Change:
    return lambda d: d["powertrains"]["petrol"].update(values)


def _top(**values: Any) -> Change:
    return lambda d: d.update(values)


_ROW = {"min_distance_km": "0", "low_ratio": "0.8", "high_ratio": "1.2"}


@pytest.mark.parametrize(
    "change",
    [
        _top(schema_version=2),
        _top(schema_version=True),
        _top(model_id="Bad Id"),
        _top(version=""),
        _top(kind="machine_learning"),
        _top(maturity="great"),
        _top(dataset=[]),
        _top(reference_temperature_c=20),
        _top(powertrains={"diesel": {}}),
        _top(powertrains={"petrol": []}),
        _petrol(a="1e3"),
        _petrol(a="9" * 65),
        _petrol(a="-1"),
        _petrol(a="0", b="0", c="0"),
        _petrol(speed_min_kmh="0"),
        _petrol(speed_max_kmh="10"),
        _petrol(distance_max_km="0"),
        _petrol(temperature=[]),
        _petrol(temperature={}),
        _petrol(temperature=[{"celsius": "0", "factor": "0"}]),
        _petrol(temperature=[{"celsius": "0", "factor": "1"}, {"celsius": "0", "factor": "1"}]),
        _petrol(intervals=[_ROW | {"min_distance_km": "1"}]),
        _petrol(intervals=[_ROW | {"low_ratio": "2"}]),
        _petrol(intervals=[_ROW, _ROW]),
        _petrol(interval_coverage_percent=0),
        _petrol(interval_coverage_percent="80"),
        _petrol(evaluation=None),
    ],
)
def test_invalid_artifact_is_rejected(tmp_path: Path, change: Change) -> None:
    document = artifact()
    change(document)
    with pytest.raises(RouteModelError, match=r"route-model-v1\.json is invalid"):
        JsonRouteModel(write_artifact(tmp_path, document)).load()


@pytest.mark.parametrize("content", [b"{", b"[]", b"\xff", b"[" * 100_000])
def test_unparseable_artifact_is_rejected(tmp_path: Path, content: bytes) -> None:
    path = tmp_path / "m.json"
    path.write_bytes(content)
    with pytest.raises(RouteModelError, match="invalid"):
        JsonRouteModel(path).load()


def test_missing_and_oversized_artifacts(tmp_path: Path) -> None:
    with pytest.raises(RouteModelError, match="cannot be read"):
        JsonRouteModel(tmp_path / "absent.json").load()
    big = tmp_path / "big.json"
    big.write_bytes(b" " * (route_model.MAX_ARTIFACT_BYTES + 1))
    with pytest.raises(RouteModelError, match="larger than"):
        JsonRouteModel(big).load()


@pytest.mark.skipif(not DEFAULT_ROUTE_MODEL_PATH.is_file(), reason="no committed model artifact")
def test_committed_artifact_loads_and_predicts() -> None:
    model = JsonRouteModel(DEFAULT_ROUTE_MODEL_PATH).load()
    for powertrain in model.powertrains:
        for cycle in (RatingCycle.EPA_LABEL, RatingCycle.WLTP):
            short = replace(
                REQUEST,
                powertrain=powertrain,
                rating_cycle=cycle,
                distance_km=Fraction(10),
                duration_seconds=900,
            )
            result = predict(short, model)
            assert isinstance(result, Prediction)
            assert result.consumption_l_per_100km > 0
            assert result.range is not None
            assert result.range.low <= result.range.high
            # An intercity trip is outside what the committed model was tested on.
            long = replace(short, distance_km=Fraction(150), duration_seconds=5400)
            assert predict(long, model) is UnavailableReason.OUTSIDE_MODEL_RANGE
