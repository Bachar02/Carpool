"""VED weekly CSVs and static spreadsheets -> one row per trip (``trips.csv``).

No coordinates are read or written.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path

import numpy as np
import pandas as pd

from vedml import fuel

COLUMNS = {
    "DayNum": "day",
    "VehId": "vehicle",
    "Trip": "trip",
    "Timestamp(ms)": "t_ms",
    "Vehicle Speed[km/h]": "speed",
    "MAF[g/sec]": "maf",
    "Engine RPM[RPM]": "rpm",
    "Absolute Load[%]": "load",
    "OAT[DegC]": "oat",
    "Fuel Rate[L/hr]": "fuel_rate",
    "Short Term Fuel Trim Bank 1[%]": "stft1",
    "Short Term Fuel Trim Bank 2[%]": "stft2",
    "Long Term Fuel Trim Bank 1[%]": "ltft1",
    "Long Term Fuel Trim Bank 2[%]": "ltft2",
}
SEGMENT_KM = 1.0


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def displacement_litres(text: object) -> float:
    match = re.search(r"(\d+(?:\.\d+)?)\s*L\b", str(text))
    return float(match.group(1)) if match else float("nan")


def load_vehicles(path: Path) -> pd.DataFrame:
    """The ICE & HEV static sheet. PHEV and EV vehicles are out of scope."""
    sheet = pd.read_excel(path)
    engine = sheet["Engine Configuration & Displacement"].astype(str)
    diesel = engine.str.contains("DSL|DIESEL", case=False)
    return pd.DataFrame(
        {
            "vehicle": sheet["VehId"].astype(int),
            # A diesel engine needs another AFR and density; it is labelled and later removed.
            "type": sheet["Vehicle Type"].astype(str).str.strip().mask(diesel, "diesel"),
            "displacement_l": sheet["Engine Configuration & Displacement"].map(displacement_litres),
            "engine": engine,
        }
    )


def segment_speed_sq(speed: np.ndarray, dt: np.ndarray) -> float:
    """Distance-weighted mean of v² over consecutive ~1 km segments (for the per-segment test)."""
    km = speed * dt / 3600.0
    total = km.sum()
    if total <= 0:
        return float("nan")
    index = (np.cumsum(km) - km) // SEGMENT_KM
    seg_km = np.bincount(index.astype(int), weights=km)
    seg_h = np.bincount(index.astype(int), weights=dt / 3600.0)
    ok = seg_h > 0
    v = seg_km[ok] / seg_h[ok]
    return float((seg_km[ok] * v**2).sum() / seg_km[ok].sum())


def summarise_trip(data: dict[str, np.ndarray], displacement_l: float) -> dict:
    t = data["t_s"]
    dt = fuel.step_seconds(t)
    speed = fuel.hold(t, data["speed"], fuel.HOLD_S["speed"])
    elapsed = float(t[-1] - t[0])
    integrated = float(dt.sum())
    ok = ~np.isnan(speed)
    speed_covered = float(dt[ok].sum())
    distance = float((speed[ok] * dt[ok]).sum() / 3600.0)
    row = {
        "elapsed_s": elapsed,
        "duration_s": speed_covered,
        "gap_share": 1.0 - speed_covered / elapsed if elapsed > 0 else 1.0,
        "distance_km": distance,
        "temperature_c": float(np.nanmedian(data["oat"]))
        if np.any(~np.isnan(data["oat"]))
        else np.nan,
        "seg_v2": segment_speed_sq(np.where(ok, speed, 0.0), np.where(ok, dt, 0.0)),
        "method": "none",
        "litres": np.nan,
        "fuel_coverage": 0.0,
    }
    if integrated <= 0:
        return row
    by_method = fuel.rates(data, displacement_l)
    for name in fuel.METHODS:
        litres, coverage = fuel.integrate(by_method[name], dt)
        row[f"litres_{name}"] = litres if coverage >= fuel.MIN_SIGNAL_COVERAGE else np.nan
        if row["method"] == "none" and coverage >= fuel.MIN_SIGNAL_COVERAGE:
            row.update(method=name, litres=litres, fuel_coverage=coverage)
    return row


def extract(csv_dir: Path, static_ice: Path) -> pd.DataFrame:
    vehicles = load_vehicles(static_ice).set_index("vehicle")
    files = sorted(csv_dir.rglob("VED_*_week.csv"))
    if not files:
        raise SystemExit(f"no weekly CSV files under {csv_dir}")
    parts: list[pd.DataFrame] = []
    for number, path in enumerate(files, 1):
        frame = pd.read_csv(path, usecols=list(COLUMNS)).rename(columns=COLUMNS)
        frame = frame[frame["vehicle"].isin(vehicles.index)]
        # Narrow types keep the whole year (about 3 GB of CSV) in memory.
        small = [c for c in frame.columns if c not in ("day", "vehicle", "trip", "t_ms")]
        frame = frame.astype({c: "float32" for c in small})
        parts.append(frame)
        print(f"read {number}/{len(files)} {path.name}", flush=True)
    data = pd.concat(parts, ignore_index=True)
    del parts
    signals = [c for c in data.columns if c not in ("day", "vehicle", "trip", "t_ms")]
    rows = []
    # A trip spanning two weekly files is joined here, because grouping follows concatenation.
    for (vehicle, trip), group in data.groupby(["vehicle", "trip"], sort=True):
        group = group.sort_values("t_ms", kind="stable")
        arrays = {name: group[name].to_numpy(dtype=float) for name in signals}
        arrays["t_s"] = group["t_ms"].to_numpy(dtype=float) / 1000.0
        info = vehicles.loc[vehicle]
        row = summarise_trip(arrays, float(info["displacement_l"]))
        row.update(vehicle=int(vehicle), trip=int(trip), day=int(group["day"].min()),
                   type=info["type"])  # fmt: skip
        rows.append(row)
    return pd.DataFrame(rows)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv-dir", type=Path, required=True)
    parser.add_argument("--static-ice", type=Path, required=True)
    parser.add_argument("--work-dir", type=Path, required=True)
    args = parser.parse_args()
    args.work_dir.mkdir(parents=True, exist_ok=True)
    trips = extract(args.csv_dir, args.static_ice)
    trips.to_csv(args.work_dir / "trips.csv", index=False, lineterminator="\n")
    checks = {
        str(p.relative_to(args.csv_dir).as_posix()): sha256(p)
        for p in sorted(args.csv_dir.rglob("*.csv"))
    }
    checks[args.static_ice.name] = sha256(args.static_ice)
    (args.work_dir / "input_checksums.json").write_text(json.dumps(checks, indent=1) + "\n")
    print(f"{len(trips)} trips written")


if __name__ == "__main__":
    main()
