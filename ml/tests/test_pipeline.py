"""Synthetic inputs only: no VED data is needed or committed."""

import numpy as np
import pandas as pd

from vedml import dataset, evaluate, extract, fuel, models


def test_maf_conversion_applies_trims_afr_and_density():
    correction = fuel.trim_correction(
        np.array([10.0]), np.array([np.nan]), np.array([2.0]), np.array([4.0])
    )
    assert np.isclose(correction[0], 1.13)
    litres = fuel.litres_per_hour_from_maf(np.array([14.08]), np.array([1.0]))
    assert np.isclose(litres[0], 3600 / 750)


def test_hold_expires_and_gaps_are_not_integrated():
    t = np.array([0.0, 4.0, 9.0, 100.0])
    held = fuel.hold(t, np.array([1.0, np.nan, np.nan, np.nan]), 5.0)
    assert held[1] == 1.0 and np.isnan(held[2])
    assert fuel.step_seconds(t).tolist() == [4.0, 5.0, 0.0, 0.0]


def trip(**signals):
    n = 600
    data = {name: np.full(n, np.nan) for name in [*fuel.HOLD_S, "oat"]}
    data.update({k: np.full(n, float(v)) for k, v in signals.items()})
    data["t_s"] = np.arange(n, dtype=float)
    return data


def test_summary_prefers_logged_rate_then_maf_then_load():
    row = extract.summarise_trip(trip(speed=60, fuel_rate=3.6, maf=10, rpm=1500), 2.0)
    assert row["method"] == "fuel_rate"
    assert np.isclose(row["litres"], 3.6 * 599 / 3600)
    assert np.isclose(row["distance_km"], 599 / 60)
    assert extract.summarise_trip(trip(speed=60, maf=10, rpm=1500), 2.0)["method"] == "maf"
    assert extract.summarise_trip(trip(speed=60, load=30, rpm=1500), 2.0)["method"] == "load_rpm"
    assert extract.summarise_trip(trip(speed=60), 2.0)["method"] == "none"


def test_engine_off_burns_nothing():
    row = extract.summarise_trip(trip(speed=30, maf=3, rpm=0), 2.0)
    assert row["litres"] == 0.0


def synthetic(vehicles=30, trips=60):
    rng = np.random.default_rng(1)
    speed = rng.uniform(10, 100, vehicles * trips)
    level = np.repeat(rng.uniform(5, 12, vehicles), trips)
    truth = np.array([8.0, 0.6, 0.00005])
    truth = truth / (models.basis(np.array([46.5])) @ truth)[0]
    frame = pd.DataFrame(
        {
            "vehicle": np.repeat(np.arange(vehicles), trips),
            "speed_kmh": speed,
            "seg_v2": speed**2,
            "temperature_c": np.nan,
            "distance_km": 5.0,
            "l_per_100km": level * (models.basis(speed) @ truth),
        }
    )
    return frame, truth


def test_curve_fit_recovers_a_known_curve():
    frame, truth = synthetic()
    fitted = models.fit_curve(frame, temperature=False)
    speeds = np.array([15.0, 46.5, 95.0])
    np.testing.assert_allclose(fitted.speed_factor(speeds), models.basis(speeds) @ truth, rtol=0.03)


def test_splits_never_share_a_vehicle():
    frame, _ = synthetic()
    seen = []
    for train, test in evaluate.split_vehicles(frame):
        assert not set(frame.vehicle.iloc[train]) & set(frame.vehicle.iloc[test])
        seen.extend(test)
    assert sorted(seen) == list(range(len(frame)))


def test_vehicle_level_ignores_the_evaluated_group():
    actual = np.array([100.0, 100.0, 5.0, 5.0, 5.0, 5.0, 5.0])
    group = np.array([0, 0, 1, 2, 3, 4, 5])
    level = evaluate.other_trips_level(actual, np.ones(7), np.zeros(7, dtype=int), group)
    assert level[0] == 5.0 and level[1] == 5.0


def test_ml_rule_needs_ten_percent_and_no_worse_stratum():
    def result(mae, slow):
        return {"overall": {"mae": mae}, "by_speed": {"slow": {"mae": slow}}, "by_distance": {}}

    curve = result(1.0, 1.0)
    candidates = {"a": result(0.95, 0.9), "b": result(0.89, 1.06), "c": result(0.89, 1.04)}
    assert evaluate.ml_replaces(curve, candidates) == {"a": False, "b": False, "c": True}


def test_numbers_match_the_artifact_pattern():
    assert evaluate.number(0.00005, 12) == "0.00005"
    assert evaluate.number(20.0, 1) == "20"
    assert evaluate.number(-1e-9, 2) == "0"


def test_cleaning_counts_each_rule():
    frame = pd.DataFrame(
        {
            "type": ["ICE Vehicle"] * 12,
            "vehicle": 1,
            "trip": range(12),
            "duration_s": [60] + [600] * 11,
            "distance_km": 8.0,
            "gap_share": 0.0,
            "method": "maf",
            "litres": 0.6,
        }
    )
    kept, log = dataset.clean(frame)
    assert len(kept) == 11 and ("removed: duration under 120 s", 1) in log
