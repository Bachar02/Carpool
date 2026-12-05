"""Per-trip fuel use from OBD-II signals, after Algorithm 1 of the VED paper (arXiv 1905.02081).

Priority: logged fuel rate, else mass air flow, else MAF estimated from absolute load and RPM.
Unlike the paper, which chooses per sample, one method is chosen per trip (the first one that
covers enough of the trip), so a trip is never a silent mixture of methods.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

AFR = 14.08  # stoichiometric ratio for E10, from the VED paper
FUEL_DENSITY_G_PER_L = 750.0  # assumption (E10 petrol); the paper gives none
AIR_DENSITY_KG_PER_M3 = 1.2  # assumption; the paper gives none

MAX_GAP_S = 10.0  # a longer gap between rows is not integrated
MIN_SIGNAL_COVERAGE = 0.90
# A reading is carried forward at most this long (about three sampling periods, Table II).
HOLD_S = {
    "speed": 5.0,
    "rpm": 8.0,
    "maf": 8.0,
    "fuel_rate": 15.0,
    "load": 15.0,
    "stft1": 15.0,
    "stft2": 15.0,
    "ltft1": 90.0,
    "ltft2": 90.0,
}
METHODS = ("fuel_rate", "maf", "load_rpm")


def hold(t_s: np.ndarray, values: np.ndarray, max_age_s: float) -> np.ndarray:
    """Carry each reading forward for at most ``max_age_s`` seconds."""
    series = pd.Series(values)
    stamp = pd.Series(np.where(series.notna(), t_s, np.nan)).ffill()
    held = series.ffill().to_numpy(dtype=float, copy=True)
    held[~(t_s - stamp.to_numpy() <= max_age_s)] = np.nan
    return held


def trim_correction(stft1, stft2, ltft1, ltft2) -> np.ndarray:
    """1 + STFT/100 + LTFT/100, averaging the banks that report; a missing trim counts as 0."""

    def banks(first, second):
        both = np.vstack([first, second])
        count = (~np.isnan(both)).sum(axis=0)
        return np.where(count > 0, np.nansum(both, axis=0) / np.maximum(count, 1), 0.0)

    return 1.0 + banks(stft1, stft2) / 100.0 + banks(ltft1, ltft2) / 100.0


def litres_per_hour_from_maf(maf_g_s: np.ndarray, correction: np.ndarray) -> np.ndarray:
    return maf_g_s * correction / AFR / FUEL_DENSITY_G_PER_L * 3600.0


def maf_from_load(load_percent, displacement_l, rpm):
    """Air mass flow in g/s: load × air density × displacement × RPM / 120."""
    return load_percent / 100.0 * AIR_DENSITY_KG_PER_M3 * displacement_l * rpm / 120.0


def step_seconds(t_s: np.ndarray) -> np.ndarray:
    """Duration each row stands for; gaps above MAX_GAP_S contribute nothing."""
    dt = np.append(np.diff(t_s), 0.0)
    return np.where((dt > 0) & (dt <= MAX_GAP_S), dt, 0.0)


def rates(trip: dict[str, np.ndarray], displacement_l: float) -> dict[str, np.ndarray]:
    """Fuel rate in L/h per row for each method (NaN where its signals are missing)."""
    t = trip["t_s"]
    held = {name: hold(t, trip[name], age) for name, age in HOLD_S.items()}
    correction = trim_correction(held["stft1"], held["stft2"], held["ltft1"], held["ltft2"])
    engine_off = held["rpm"] == 0
    out = {"fuel_rate": held["fuel_rate"]}
    out["maf"] = np.where(engine_off, 0.0, litres_per_hour_from_maf(held["maf"], correction))
    estimated = maf_from_load(held["load"], displacement_l, held["rpm"])
    out["load_rpm"] = np.where(engine_off, 0.0, litres_per_hour_from_maf(estimated, correction))
    return out


def integrate(rate_l_h: np.ndarray, dt: np.ndarray) -> tuple[float, float]:
    """(litres, share of the time covered). Uncovered time is filled at the covered mean rate."""
    total = dt.sum()
    ok = ~np.isnan(rate_l_h)
    covered = dt[ok].sum()
    if total <= 0 or covered <= 0:
        return float("nan"), 0.0
    mean_rate = float((rate_l_h[ok] * dt[ok]).sum() / covered)
    return mean_rate * total / 3600.0, float(covered / total)
