"""Held-out-vehicle evaluation, ADR-0011 promotion rules, and the model artifact."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.model_selection import GroupKFold

from vedml import dataset, models

FOLDS = 5
MIN_OTHER_TRIPS = 5
COVERAGE_PERCENT = 80
INTERVAL_STARTS = (0.0, 3.0, 8.0, 15.0)
MIN_INTERVAL_TRIPS = 300
SPEED_MULTIPLIERS = (0.9, 1.1, 1.2, 1.35)
ML_NAMES = ("hist_gradient_boosting", "random_forest")
VARIANTS = ("route_blind", "speed_curve", "speed_curve_temp", "curve_segment", *ML_NAMES)


def other_trips_level(actual, factor, vehicle, group, estimator: str = "median") -> np.ndarray:
    """Vehicle level for each trip from the same vehicle's trips in *other* groups (days).

    NaN when fewer than MIN_OTHER_TRIPS remain. The evaluated trip is never used.
    """
    level = np.full(len(actual), np.nan)
    ratio = actual / factor
    for car in np.unique(vehicle):
        rows = np.flatnonzero(vehicle == car)
        for key in np.unique(group[rows]):
            inside = rows[group[rows] == key]
            outside = rows[group[rows] != key]
            if len(outside) < MIN_OTHER_TRIPS:
                continue
            if estimator == "median":
                level[inside] = np.median(ratio[outside])
            else:  # ratio of sums
                level[inside] = actual[outside].sum() / factor[outside].sum()
    return level


def metrics(actual: np.ndarray, predicted: np.ndarray) -> dict:
    error = predicted - actual
    return {
        "trips": int(len(actual)),
        "mae": float(np.mean(np.abs(error))),
        "rmse": float(np.sqrt(np.mean(error**2))),
        "mape": float(np.mean(np.abs(error) / actual) * 100.0),
        "bias": float(np.mean(error)),
    }


def split_vehicles(frame: pd.DataFrame):
    splitter = GroupKFold(n_splits=FOLDS, shuffle=True, random_state=models.SEED)
    for train, test in splitter.split(frame, groups=frame["vehicle"]):
        if set(frame["vehicle"].iloc[train]) & set(frame["vehicle"].iloc[test]):
            raise AssertionError("a vehicle is on both sides of a split")
        yield train, test


def out_of_fold(frame: pd.DataFrame):
    """Factors for every trip from models that never saw the trip's vehicle."""
    n = len(frame)
    factors = {name: np.ones(n) for name in VARIANTS}
    shifted = {(m, v): np.ones(n) for m in SPEED_MULTIPLIERS for v in VARIANTS}
    fold = np.zeros(n, dtype=int)
    for number_, (train_rows, test_rows) in enumerate(split_vehicles(frame)):
        train, test = frame.iloc[train_rows].reset_index(drop=True), frame.iloc[test_rows]
        fold[test_rows] = number_
        fitted = {
            "speed_curve": models.fit_curve(train, temperature=False),
            "speed_curve_temp": models.fit_curve(train, temperature=True),
            "curve_segment": models.fit_curve(train, temperature=True, segmented=True),
            **{name: models.Learned(name).fit(train) for name in ML_NAMES},
        }
        for name, model in fitted.items():
            factors[name][test_rows] = model.factor(test)
            for multiplier in SPEED_MULTIPLIERS:
                shifted[multiplier, name][test_rows] = model.factor(test, multiplier)
    return factors, shifted, fold


def intervals(ratio: np.ndarray, distance: np.ndarray) -> list[dict]:
    """10th and 90th percentile of actual/predicted per distance row."""
    starts = list(INTERVAL_STARTS)
    while len(starts) > 1:
        edges = [*starts, np.inf]
        counts = [
            ((distance >= a) & (distance < b)).sum()
            for a, b in zip(edges[:-1], edges[1:], strict=True)
        ]
        small = [i for i, c in enumerate(counts) if c < MIN_INTERVAL_TRIPS]
        if not small:
            break
        del starts[max(small[-1], 1)]
    tail = (100 - COVERAGE_PERCENT) / 2
    rows = []
    for index, start in enumerate(starts):
        stop = starts[index + 1] if index + 1 < len(starts) else np.inf
        mask = (distance >= start) & (distance < stop)
        low, high = np.percentile(ratio[mask], [tail, 100 - tail])
        rows.append(
            {
                "min_distance_km": float(start),
                "low_ratio": float(low),
                "high_ratio": float(high),
                "trips": int(mask.sum()),
            }
        )
    return rows


def interval_bounds(rows: list[dict], distance: np.ndarray):
    starts = np.array([r["min_distance_km"] for r in rows])
    index = np.searchsorted(starts, distance, side="right") - 1
    low = np.array([r["low_ratio"] for r in rows])[index]
    high = np.array([r["high_ratio"] for r in rows])[index]
    return low, high


def calibration(ratio, distance, fold, vehicle) -> dict:
    """Interval limits from four folds, coverage measured on the fifth."""
    inside = np.zeros(len(ratio), dtype=bool)
    for number_ in np.unique(fold):
        test = fold == number_
        low, high = interval_bounds(intervals(ratio[~test], distance[~test]), distance[test])
        inside[test] = (ratio[test] >= low) & (ratio[test] <= high)
    bands = dataset.band(pd.Series(distance), dataset.DISTANCE_BANDS)
    per_vehicle = pd.Series(inside).groupby(vehicle).mean()
    return {
        "overall_percent": float(inside.mean() * 100),
        "by_distance": {str(b): float(inside[bands == b].mean() * 100) for b in np.unique(bands)},
        "vehicle_p10_percent": float(per_vehicle.quantile(0.1) * 100),
        "vehicle_median_percent": float(per_vehicle.median() * 100),
    }


def bootstrap_difference(actual, base, model, vehicle, repeats: int = 2000) -> list[float]:
    """95% interval of (baseline MAPE - model MAPE), resampling whole vehicles."""
    difference = (np.abs(base - actual) - np.abs(model - actual)) / actual * 100
    table = pd.DataFrame({"v": vehicle, "d": difference}).groupby("v")["d"].agg(["sum", "size"])
    rng = np.random.default_rng(models.SEED)
    pick = rng.integers(0, len(table), (repeats, len(table)))
    sums, sizes = table["sum"].to_numpy(), table["size"].to_numpy()
    values = sums[pick].sum(axis=1) / sizes[pick].sum(axis=1)
    return [float(q) for q in np.percentile(values, [2.5, 97.5])]


def ml_replaces(curve: dict, candidates: dict[str, dict]) -> dict[str, bool]:
    """ADR-0011 rule 2 for one powertrain, per candidate."""
    verdict = {}
    for name, result in candidates.items():
        better = result["overall"]["mae"] <= 0.9 * curve["overall"]["mae"]
        worse = any(
            result[key][label]["mae"] > 1.05 * curve[key][label]["mae"]
            for key in ("by_speed", "by_distance")
            for label in curve[key]
        )
        verdict[name] = bool(better and not worse)
    return verdict


def evaluate_powertrain(frame: pd.DataFrame) -> dict:
    actual = frame["l_per_100km"].to_numpy()
    vehicle = frame["vehicle"].to_numpy()
    day = np.floor(frame["day"].to_numpy())
    distance = frame["distance_km"].to_numpy()
    factors, shifted, fold = out_of_fold(frame)
    predictions = {
        name: other_trips_level(actual, factors[name], vehicle, day) * factors[name]
        for name in VARIANTS
    }
    used = np.logical_and.reduce([~np.isnan(p) for p in predictions.values()])
    labels_by_key = {
        "by_speed": dataset.band(frame["speed_kmh"], dataset.SPEED_BANDS),
        "by_distance": dataset.band(frame["distance_km"], dataset.DISTANCE_BANDS),
        "by_temperature": dataset.band(frame["temperature_c"], dataset.TEMPERATURE_BANDS),
    }
    results = {}
    for name in VARIANTS:
        entry = {"overall": metrics(actual[used], predictions[name][used])}
        for key, labels in labels_by_key.items():
            entry[key] = {}
            for label in np.unique(labels[used]):
                mask = used & (labels == label)
                entry[key][str(label)] = metrics(actual[mask], predictions[name][mask])
        results[name] = entry

    sensitivity = {}
    trip_order = np.arange(len(frame))
    for name in ("route_blind", "speed_curve", "speed_curve_temp"):
        item = {}
        for label, group, estimator in (
            ("leave_trip_out", trip_order, "median"),
            ("ratio_of_sums_level", day, "sums"),
        ):
            level = other_trips_level(actual, factors[name], vehicle, group, estimator)
            mask = used & ~np.isnan(level)
            item[label] = metrics(actual[mask], (level * factors[name])[mask])
        if name != "route_blind":
            level = other_trips_level(actual, factors[name], vehicle, day)
            for multiplier in SPEED_MULTIPLIERS:
                changed = shifted[multiplier, name]
                entry = metrics(actual[used], (level * changed)[used])
                change = changed[used] / factors[name][used] - 1
                entry["mean_prediction_change_percent"] = float(np.mean(change) * 100)
                item[f"speed_x{multiplier}"] = entry
        sensitivity[name] = item

    base = results["route_blind"]["overall"]["mape"]
    use_temperature = (
        results["speed_curve_temp"]["overall"]["mape"] < results["speed_curve"]["overall"]["mape"]
    )
    chosen = "speed_curve_temp" if use_temperature else "speed_curve"
    # ADR-0011 rule 1 on the speed curve itself, and the shipped variant must also pass it.
    curve_ships = all(results[n]["overall"]["mape"] < base for n in ("speed_curve", chosen))
    ratio = actual[used] / predictions[chosen][used]
    return {
        "trips_available": int(len(frame)),
        "held_out_trips": int(used.sum()),
        "held_out_vehicles": int(len(np.unique(vehicle[used]))),
        "results": results,
        "sensitivity": sensitivity,
        "curve_ships": bool(curve_ships),
        "chosen_curve": chosen,
        "temperature_included": bool(use_temperature),
        "ml_replaces_curve": ml_replaces(results[chosen], {n: results[n] for n in ML_NAMES}),
        "mape_gain_vs_route_blind_ci95": bootstrap_difference(
            actual[used], predictions["route_blind"][used], predictions[chosen][used], vehicle[used]
        ),
        "intervals": intervals(ratio, distance[used]),
        "calibration": calibration(ratio, distance[used], fold[used], vehicle[used]),
    }


def number(value: float, places: int) -> str:
    """A plain decimal string (no exponent), as the artifact format requires."""
    text = f"{value:.{places}f}"
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return "0" if text in ("-0", "") else text


def artifact_entry(frame: pd.DataFrame, evaluation: dict) -> dict:
    """Final coefficients fitted on every vehicle; intervals and metrics from held-out folds."""
    curve = models.fit_curve(frame, temperature=evaluation["temperature_included"])
    a, b, c = curve.coefficients
    speed_low, speed_high = np.percentile(frame["speed_kmh"], [1, 99])
    # No temperature effect shipped: a flat 1 over the observed range, so that the backend can
    # still tell whether a user's temperature lies outside the training data.
    observed = frame["temperature_c"].dropna().quantile([0.01, 0.99])
    table = curve.temperature or [(round(float(t)), 1.0) for t in observed]
    results = evaluation["results"]
    return {
        "a": number(a, 10),
        "b": number(b, 10),
        "c": number(c, 12),
        "speed_min_kmh": number(speed_low, 1),
        "speed_max_kmh": number(speed_high, 1),
        "distance_max_km": number(np.percentile(frame["distance_km"], 99), 1),
        "temperature": [{"celsius": number(t, 1), "factor": number(f, 4)} for t, f in table],
        "interval_coverage_percent": COVERAGE_PERCENT,
        "intervals": [
            {
                "min_distance_km": number(r["min_distance_km"], 1),
                "low_ratio": number(r["low_ratio"], 3),
                "high_ratio": number(r["high_ratio"], 3),
            }
            for r in evaluation["intervals"]
        ],
        "evaluation": {
            "route_blind_mape_percent": number(results["route_blind"]["overall"]["mape"], 2),
            "model_mape_percent": number(results[evaluation["chosen_curve"]]["overall"]["mape"], 2),
            "held_out_trips": evaluation["held_out_trips"],
            "held_out_vehicles": evaluation["held_out_vehicles"],
        },
    }


def data_summary(raw: pd.DataFrame, kept: pd.DataFrame) -> dict:
    out: dict = {}
    for name, group in raw.assign(powertrain=raw["type"].map(dataset.TYPES)).groupby("powertrain"):
        out[name] = {
            "raw_trips": int(len(group)),
            "raw_vehicles": int(group["vehicle"].nunique()),
            "raw_method_trips": group["method"].value_counts().to_dict(),
        }
    for name, group in kept.groupby("powertrain"):
        out[name].update(
            kept_trips=int(len(group)),
            kept_vehicles=int(group["vehicle"].nunique()),
            kept_method_trips=group["method"].value_counts().to_dict(),
            kept_method_vehicles=group.groupby("method")["vehicle"].nunique().to_dict(),
            l_per_100km_quantiles=group["l_per_100km"].quantile([0.05, 0.5, 0.95]).tolist(),
            fleet_l_per_100km=float(group["litres"].sum() / group["distance_km"].sum() * 100),
            speed_quantiles=group["speed_kmh"].quantile([0.01, 0.5, 0.99]).tolist(),
            distance_quantiles=group["distance_km"].quantile([0.5, 0.9, 0.99]).tolist(),
            temperature_known_share=float(group["temperature_c"].notna().mean()),
            temperature_range=group["temperature_c"].quantile([0.01, 0.99]).tolist(),
        )
    pairs = {}
    for first, second in (("fuel_rate", "maf"), ("fuel_rate", "load_rpm"), ("maf", "load_rpm")):
        columns = [f"litres_{first}", f"litres_{second}"]
        if not set(columns) <= set(raw.columns):
            continue
        both = raw[[*columns, "vehicle", "distance_km"]].dropna()
        both = both[(both["distance_km"] >= 1) & (both[columns[0]] > 0)]
        if len(both):
            r = both[columns[1]] / both[columns[0]]
            pairs[f"{second}_over_{first}"] = {
                "trips": int(len(both)),
                "vehicles": int(both["vehicle"].nunique()),
                "p10": float(r.quantile(0.1)),
                "median": float(r.median()),
                "p90": float(r.quantile(0.9)),
            }
    out["method_agreement"] = pairs
    return out


# Lead decision (ADR-0011 amendment): passes rule 1 overall, but is worse than ignoring the route
# above 60 km/h and above 15 km, which is where carpool trips are.
WITHHELD = frozenset({"hybrid"})


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work-dir", type=Path, required=True)
    parser.add_argument("--artifact", type=Path, required=True)
    parser.add_argument("--retrieved-on", required=True, help="YYYY-MM-DD of the VED download")
    args = parser.parse_args()
    raw = pd.read_csv(args.work_dir / "trips.csv")
    raw = raw[raw["type"].isin(list(dataset.TYPES))]
    kept, log = dataset.clean(raw)
    report = {"cleaning": log, "data": data_summary(raw, kept), "powertrains": {}}
    entries = {}
    for name in ("petrol", "hybrid"):
        frame = kept[kept["powertrain"] == name].reset_index(drop=True)
        evaluation = evaluate_powertrain(frame)
        report["powertrains"][name] = evaluation
        if evaluation["curve_ships"] and name not in WITHHELD:
            entries[name] = artifact_entry(frame, evaluation)
    # Rule 2 replaces the curve only if one ML model passes for *each* powertrain.
    replacing = [
        m
        for m in ML_NAMES
        if all(e["ml_replaces_curve"][m] for e in report["powertrains"].values())
    ]
    report["ml_passing_rule_2_for_every_powertrain"] = replacing
    if replacing:
        raise SystemExit(f"{replacing} pass ADR-0011 rule 2; the artifact format needs a decision")
    artifact = {
        "schema_version": 1,
        "model_id": "ved_speed_curve",
        "version": "1.0.0",
        "kind": "physics_informed_regression",
        "maturity": "experimental",
        "dataset": {
            "name": "Vehicle Energy Dataset (VED)",
            "url": "https://github.com/gsoh/VED",
            "licence": "Apache-2.0",
            "retrieved_on": args.retrieved_on,
        },
        "reference_temperature_c": number(models.REFERENCE_TEMPERATURE_C, 1),
        "powertrains": entries,
    }
    for target, content in ((args.work_dir / "results.json", report), (args.artifact, artifact)):
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(content, indent=2) + "\n", encoding="utf-8", newline="\n")
    for name, evaluation in report["powertrains"].items():
        summary = {v: round(r["overall"]["mape"], 2) for v, r in evaluation["results"].items()}
        print(name, summary, "ships:", evaluation["curve_ships"], evaluation["chosen_curve"])


if __name__ == "__main__":
    main()
