"""Cleaning rules (fixed before any model was fitted) and bands used for reporting."""

from __future__ import annotations

import numpy as np
import pandas as pd

TYPES = {"ICE": "petrol", "ICE Vehicle": "petrol", "HEV": "hybrid"}
MIN_DURATION_S = 120.0
MIN_DISTANCE_KM = 1.0
MAX_GAP_SHARE = 0.05
MIN_SPEED_KMH = 5.0
MAX_SPEED_KMH = 130.0
MIN_L_PER_100KM = 1.0
MAX_L_PER_100KM = 40.0
MIN_TRIPS_PER_VEHICLE = 10
# -40 degC is the OBD-II floor value; readings outside this window are treated as missing.
PLAUSIBLE_TEMPERATURE_C = (-30.0, 45.0)

SPEED_BANDS = (
    (0, 30, "under_30"),
    (30, 60, "30_to_60"),
    (60, 90, "60_to_90"),
    (90, np.inf, "over_90"),
)
DISTANCE_BANDS = ((0, 3, "1_to_3"), (3, 8, "3_to_8"), (8, 15, "8_to_15"), (15, np.inf, "over_15"))
TEMPERATURE_BANDS = (
    (-np.inf, 0, "below_0"),
    (0, 10, "0_to_10"),
    (10, 20, "10_to_20"),
    (20, np.inf, "20_and_up"),
)


def band(values: pd.Series, bands) -> np.ndarray:
    """Half-open bands [low, high); missing values are labelled ``missing``."""
    x = values.to_numpy(dtype=float)
    return np.select(
        [(x >= low) & (x < high) for low, high, _ in bands],
        [name for *_, name in bands],
        default="missing",
    )


def clean(trips: pd.DataFrame) -> tuple[pd.DataFrame, list[tuple[str, int]]]:
    """Apply the rules in order; return kept trips and how many each rule removed."""
    log = [("trips of ICE and HEV vehicles", len(trips))]
    frame = trips.copy()
    if "temperature_c" in frame:
        plausible = frame["temperature_c"].between(*PLAUSIBLE_TEMPERATURE_C)
        frame["temperature_c"] = frame["temperature_c"].where(plausible)

    def keep(label: str, mask) -> None:
        nonlocal frame
        mask = np.asarray(mask, dtype=bool)
        log.append((f"removed: {label}", int((~mask).sum())))
        frame = frame[mask]

    keep("vehicle type not ICE or HEV", frame["type"].isin(list(TYPES)))
    keep(f"duration under {MIN_DURATION_S:.0f} s", frame["duration_s"] >= MIN_DURATION_S)
    keep(f"distance under {MIN_DISTANCE_KM} km", frame["distance_km"] >= MIN_DISTANCE_KM)
    keep(
        f"more than {MAX_GAP_SHARE:.0%} of the time without speed",
        frame["gap_share"] <= MAX_GAP_SHARE,
    )
    speed = frame["distance_km"] / (frame["duration_s"] / 3600.0)
    frame = frame.assign(speed_kmh=speed, powertrain=frame["type"].map(TYPES))
    keep(
        "average speed outside 5-130 km/h",
        frame["speed_kmh"].between(MIN_SPEED_KMH, MAX_SPEED_KMH),
    )
    keep("no fuel method covers 90% of the trip", frame["method"] != "none")
    frame = frame.assign(l_per_100km=frame["litres"] / frame["distance_km"] * 100.0)
    keep(
        "fuel use outside 1-40 L/100 km",
        frame["l_per_100km"].between(MIN_L_PER_100KM, MAX_L_PER_100KM),
    )
    counts = frame.groupby("vehicle")["trip"].transform("size")
    keep(
        f"vehicle with fewer than {MIN_TRIPS_PER_VEHICLE} usable trips",
        counts >= MIN_TRIPS_PER_VEHICLE,
    )
    log.append(("kept", len(frame)))
    return frame.reset_index(drop=True), log
