"""Models of the *relative* fuel use per km of a trip.

Vehicles are anonymised, so no official rating can be joined. Every model predicts a factor s;
trip fuel per km is ``vehicle level × s``. The route-blind (rating-only) model is s = 1.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor

SEED = 20261204
REFERENCE_TEMPERATURE_C = 20.0
TEMPERATURE_BINS = (-10.0, 0.0, 10.0, 20.0, 30.0)  # centres, 10 degC wide, ends open
MIN_BIN_TRIPS = 200
MIN_BIN_VEHICLES = 20
ITERATIONS = 6
NORMALISATION_SPEED_KMH = 46.5
ML_FEATURES = ["speed_kmh", "distance_km", "temperature_c"]


def vehicle_levels(frame: pd.DataFrame, factor: np.ndarray) -> np.ndarray:
    """Per row: the median of y/s over all trips of that row's vehicle (training data only)."""
    ratio = pd.Series(frame["l_per_100km"].to_numpy() / factor)
    return ratio.groupby(frame["vehicle"].to_numpy()).transform("median").to_numpy()


def basis(speed: np.ndarray, speed_sq: np.ndarray | None = None) -> np.ndarray:
    """Columns of f(v) = a/v + b + c·v². ``speed_sq`` overrides v² (per-segment variant)."""
    square = speed**2 if speed_sq is None else speed_sq
    return np.column_stack([1.0 / speed, np.ones_like(speed), square])


def fit_relative_lad(x: np.ndarray, z: np.ndarray, iterations: int = 40) -> np.ndarray:
    """Non-negative coefficients minimising sum |z - x·w| / z (IRLS), i.e. MAPE."""
    scale = np.abs(x).mean(axis=0)
    xs = x / scale
    weights = 1.0 / z**2
    coefficients = np.zeros(x.shape[1])
    for _ in range(iterations):
        root = np.sqrt(weights)
        active = list(range(x.shape[1]))
        while True:  # drop negative terms and refit (non-negativity)
            solution = np.linalg.lstsq(xs[:, active] * root[:, None], z * root, rcond=None)[0]
            if (solution >= 0).all() or len(active) == 1:
                break
            del active[int(np.argmin(solution))]
        coefficients = np.zeros(x.shape[1])
        coefficients[active] = np.maximum(solution, 0.0)
        residual = np.abs(z - xs @ coefficients) / z
        weights = 1.0 / (z**2 * np.maximum(residual, 0.01))
    return coefficients / scale


def temperature_bin(celsius: np.ndarray) -> np.ndarray:
    """Index into TEMPERATURE_BINS; -1 when unknown."""
    edges = (np.array(TEMPERATURE_BINS[:-1]) + np.array(TEMPERATURE_BINS[1:])) / 2.0
    return np.where(np.isnan(celsius), -1, np.searchsorted(edges, celsius, side="right"))


def temperature_factor(celsius: np.ndarray, table: list[tuple[float, float]]) -> np.ndarray:
    """Piecewise linear, flat beyond the ends, 1 when the temperature is unknown."""
    if not table:
        return np.ones_like(celsius)
    points, factors = zip(*table, strict=True)
    return np.where(np.isnan(celsius), 1.0, np.interp(celsius, points, factors))


@dataclass
class Curve:
    coefficients: np.ndarray
    temperature: list[tuple[float, float]]
    segmented: bool = False

    def speed_factor(self, speed: np.ndarray, speed_sq: np.ndarray | None = None) -> np.ndarray:
        return basis(speed, speed_sq) @ self.coefficients

    def factor(self, frame: pd.DataFrame, speed_multiplier: float = 1.0) -> np.ndarray:
        speed = frame["speed_kmh"].to_numpy() * speed_multiplier
        square = frame["seg_v2"].to_numpy() * speed_multiplier**2 if self.segmented else None
        temperature = frame["temperature_c"].to_numpy(dtype=float)
        return self.speed_factor(speed, square) * temperature_factor(temperature, self.temperature)


def fit_curve(train: pd.DataFrame, *, temperature: bool, segmented: bool = False) -> Curve:
    speed = train["speed_kmh"].to_numpy()
    square = train["seg_v2"].to_numpy() if segmented else None
    x = basis(speed, square)
    y = train["l_per_100km"].to_numpy()
    celsius = train["temperature_c"].to_numpy(dtype=float)
    factor = np.ones_like(y)
    effect = np.ones_like(y)
    table: list[tuple[float, float]] = []
    for _ in range(ITERATIONS):
        level = vehicle_levels(train, factor * effect)
        coefficients = fit_relative_lad(x, y / level / effect)
        factor = x @ coefficients
        if temperature:
            level = vehicle_levels(train, factor * effect)
            table = _temperature_table(train, y / (level * factor), celsius)
            effect = temperature_factor(celsius, table)
    at = np.array([NORMALISATION_SPEED_KMH])
    coefficients = coefficients / (basis(at) @ coefficients)[0]
    return Curve(coefficients, table, segmented)


def _temperature_table(train, residual, celsius) -> list[tuple[float, float]]:
    bins = temperature_bin(celsius)
    vehicle = train["vehicle"].to_numpy()
    medians: dict[float, float] = {}
    for index, centre in enumerate(TEMPERATURE_BINS):
        mask = bins == index
        if mask.sum() >= MIN_BIN_TRIPS and len(np.unique(vehicle[mask])) >= MIN_BIN_VEHICLES:
            medians[centre] = float(np.median(residual[mask]))
    reference = medians.get(REFERENCE_TEMPERATURE_C)
    if reference is None:
        return []
    return [(centre, value / reference) for centre, value in medians.items()]


class Learned:
    """A scikit-learn regressor of the relative factor, using only pre-trip features.

    Hyperparameters are fixed in advance; nothing is tuned on held-out vehicles.
    """

    def __init__(self, kind: str):
        self.kind = kind

    def _new(self):
        if self.kind == "hist_gradient_boosting":
            return HistGradientBoostingRegressor(
                loss="absolute_error",
                max_iter=300,
                learning_rate=0.05,
                max_leaf_nodes=15,
                min_samples_leaf=100,
                early_stopping=False,
                random_state=SEED,
            )
        return RandomForestRegressor(
            n_estimators=200, min_samples_leaf=50, max_features=1.0, random_state=SEED, n_jobs=-1
        )

    def fit(self, train: pd.DataFrame) -> Learned:
        x = train[ML_FEATURES].to_numpy(dtype=float)
        y = train["l_per_100km"].to_numpy()
        factor = np.ones_like(y)
        for _ in range(3):
            z = y / vehicle_levels(train, factor)
            self.model = self._new().fit(x, z)
            factor = np.clip(self.model.predict(x), 0.2, 5.0)
        return self

    def factor(self, frame: pd.DataFrame, speed_multiplier: float = 1.0) -> np.ndarray:
        x = frame[ML_FEATURES].to_numpy(dtype=float).copy()
        x[:, 0] *= speed_multiplier
        return np.clip(self.model.predict(x), 0.2, 5.0)
