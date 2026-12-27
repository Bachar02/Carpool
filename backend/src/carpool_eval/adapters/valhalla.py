"""Routes from Valhalla (``/route``, ``/trace_attributes``) on a 1 request/s budget (ADR-0010).

Call order: the main route, then one "avoid motorways and tolls" preference request, then
``/trace_attributes`` for every route shown, alternatives included (until 2026-12-09
alternatives were skipped, so they showed no road mix or speeds). Only the first call can fail the
lookup. Later calls are optional: on any failure, or once ``ENRICHMENT_BUDGET_SECONDS`` have
passed, what they would add is omitted. Nothing is estimated or filled in.

Rounding: distances are the provider's kilometres rounded half away from zero to 3 decimals;
durations are rounded to whole seconds; ascent and descent (summed over the elevation samples,
so they depend on the sampling interval) to whole metres; road shares to 1 decimal.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import datetime
from decimal import Decimal
from fractions import Fraction
from itertools import pairwise
from typing import Any, Final

from carpool_eval.adapters.geometry import decode_polyline, simplify
from carpool_eval.adapters.http import (
    MalformedResponseError,
    ProviderClient,
    Timing,
    as_list,
    as_number,
    as_object,
    as_string,
    parse_object,
)
from carpool_eval.domain.numbers import format_fixed, round_half_away
from carpool_eval.domain.real_world import SpeedBand
from carpool_eval.ports.providers import (
    Attribution,
    Coordinate,
    Elevation,
    LookupFailure,
    LookupFailureReason,
    Provenance,
    RoadCategory,
    RoadShare,
    Route,
    RouteResults,
    RouteVariant,
    SpeedShare,
)

PROVIDER_ID: Final = "fossgis_valhalla"
ATTRIBUTION: Final = Attribution(
    "Routing: FOSSGIS (Valhalla). Data © OpenStreetMap contributors",
    "https://www.openstreetmap.org/copyright",
)
MAX_RESPONSE_BYTES: Final = 8 * 1024 * 1024
MAX_ROUTES: Final = 3
MAX_GEOMETRY_POINTS: Final = 2000
ELEVATION_INTERVAL_M: Final = 300
ENRICHMENT_BUDGET_SECONDS: Final = 8.0
OPTIONAL_TIMEOUT_SECONDS: Final = 5.0

# "Exceeds the distance limit", "no suitable edges near location" and "no path".
_NO_ROUTE_ERRORS: Final = (154, 170, 171, 442)
_DISTANCE_TOLERANCE: Final = Fraction(1, 100)
_DURATION_TOLERANCE: Final = Fraction(5, 100)
# Below the 5 % the evaluation accepts for a speed profile (calculation-spec §5.8), so rounding
# each band never makes a route's own profile invalid.
_TRACE_LENGTH_TOLERANCE: Final = Fraction(4, 100)
_ROAD_CLASSES: Final = {
    "motorway": RoadCategory.MOTORWAY,
    "trunk": RoadCategory.MAJOR,
    "primary": RoadCategory.MAJOR,
    "secondary": RoadCategory.MAJOR,
    "tertiary": RoadCategory.LOCAL,
    "unclassified": RoadCategory.LOCAL,
    "residential": RoadCategory.LOCAL,
    "service_other": RoadCategory.LOCAL,
}


@dataclass(frozen=True, slots=True)
class _Trip:
    route: Route
    length_km: Fraction
    encoded_shape: str | None  # for trace_attributes; None for multi-leg trips


def _exact(value: object, minimum: int, maximum: int) -> Fraction:
    # Quantized first so a tiny exponent cannot create a huge denominator.
    return Fraction(as_number(value, minimum, maximum).quantize(Decimal("1e-9")))


def _optional_flag(summary: dict[str, Any], name: str) -> bool | None:
    value = summary.get(name)
    if value is not None and not isinstance(value, bool):
        raise MalformedResponseError("expected a boolean")
    return value


def _elevation(legs: list[dict[str, Any]]) -> Elevation | None:
    """``None`` unless every leg has a usable profile."""
    ascent = descent = Fraction(0)
    for leg in legs:
        samples = leg.get("elevation")
        if not isinstance(samples, list) or len(samples) < 2:
            return None
        try:
            heights = [_exact(sample, -500, 9000) for sample in samples]
        except MalformedResponseError:  # includes "no data" sentinels
            return None
        for before, after in pairwise(heights):
            ascent += max(after - before, Fraction(0))
            descent += max(before - after, Fraction(0))
    return Elevation(str(round_half_away(ascent)), str(round_half_away(descent)))


def _trip(value: object, variant: RouteVariant) -> _Trip:
    trip = as_object(value)
    if trip.get("units") != "kilometers":
        raise MalformedResponseError("unexpected units")
    summary = as_object(trip.get("summary"))
    length = _exact(summary.get("length"), 0, 100_000)
    duration = _exact(summary.get("time"), 0, 100_000_000)
    legs = [as_object(leg) for leg in as_list(trip.get("legs"))]
    shapes = [as_string(leg.get("shape")) for leg in legs]
    points = [point for shape in shapes for point in decode_polyline(shape)]
    if len(points) < 2:
        raise MalformedResponseError("no geometry")
    route = Route(
        variant=variant,
        distance_km=format_fixed(length, 3),
        duration_seconds=round_half_away(duration),
        geometry=simplify(points, MAX_GEOMETRY_POINTS),
        elevation=_elevation(legs),
        has_toll=_optional_flag(summary, "has_toll"),
        has_ferry=_optional_flag(summary, "has_ferry"),
    )
    return _Trip(route, length, shapes[0] if len(shapes) == 1 else None)


def materially_different(candidate: Route, other: Route) -> bool:
    """Distance differs by more than 1 %, duration by more than 5 %, or toll/ferry use differs."""
    distance, base = Fraction(candidate.distance_km), Fraction(other.distance_km)
    return (
        abs(distance - base) > base * _DISTANCE_TOLERANCE
        or abs(candidate.duration_seconds - other.duration_seconds)
        > other.duration_seconds * _DURATION_TOLERANCE
        or candidate.has_toll != other.has_toll
        or candidate.has_ferry != other.has_ferry
    )


def _trace_edges(body: bytes) -> list[dict[str, Any]]:
    document = parse_object(body)
    if document.get("units") != "kilometers":
        raise MalformedResponseError("unexpected units")
    return [as_object(item) for item in as_list(document.get("edges"))]


def _covers(total: Fraction, length_km: Fraction) -> bool:
    return total > 0 and abs(total - length_km) <= length_km * _TRACE_LENGTH_TOLERANCE


def road_breakdown(body: bytes, length_km: Fraction) -> tuple[RoadShare, ...] | None:
    """Distance by road category, or ``None`` if the trace does not cover the route."""
    totals = dict.fromkeys(RoadCategory, Fraction(0))
    for edge in _trace_edges(body):
        road_class = edge.get("road_class")
        category = RoadCategory.OTHER
        if edge.get("use") != "ferry" and isinstance(road_class, str):
            category = _ROAD_CLASSES.get(road_class, RoadCategory.OTHER)
        totals[category] += _exact(edge.get("length"), 0, 100_000)
    total = sum(totals.values(), Fraction(0))
    if not _covers(total, length_km):
        return None
    return tuple(
        RoadShare(category, format_fixed(km, 3), format_fixed(km * 100 / total, 1))
        for category, km in totals.items()
        if km > 0
    )


def _speed_band(speed_kmh: Fraction) -> SpeedBand:
    if speed_kmh < 30:
        return SpeedBand.UNDER_30
    if speed_kmh < 60:
        return SpeedBand.FROM_30_TO_60
    if speed_kmh < 90:
        return SpeedBand.FROM_60_TO_90
    return SpeedBand.OVER_90


def speed_profile(body: bytes, length_km: Fraction) -> tuple[SpeedShare, ...] | None:
    """Distance by modelled edge speed. ``None`` if any edge has no usable speed (nothing is
    filled in) or the trace does not cover the route."""
    totals = dict.fromkeys(SpeedBand, Fraction(0))
    for edge in _trace_edges(body):
        try:
            speed = _exact(edge.get("speed"), 0, 500)
        except MalformedResponseError:
            return None
        totals[_speed_band(speed)] += _exact(edge.get("length"), 0, 100_000)
    total = sum(totals.values(), Fraction(0))
    if not _covers(total, length_km):
        return None
    return tuple(
        SpeedShare(band, format_fixed(km, 3), format_fixed(km * 100 / total, 1))
        for band, km in totals.items()
        if km > 0
    )


def _route_request(origin: Coordinate, destination: Coordinate) -> dict[str, Any]:
    # The strings have at most 7 decimals, so the float's shortest form is the same number.
    return {
        "locations": [{"lat": float(c.lat), "lon": float(c.lon)} for c in (origin, destination)],
        "costing": "auto",
        "units": "kilometers",
        "directions_type": "none",
        "elevation_interval": ELEVATION_INTERVAL_M,
    }


class ValhallaRouting:
    def __init__(
        self, client: ProviderClient, *, clock: Callable[[], datetime], timing: Timing
    ) -> None:
        self._client = client
        self._clock = clock
        self._timing = timing

    async def find_routes(
        self, origin: Coordinate, destination: Coordinate
    ) -> RouteResults | LookupFailure:
        started = self._timing.monotonic()
        request = _route_request(origin, destination)
        main = await self._routes({**request, "alternates": 2}, RouteVariant.RECOMMENDED)
        if isinstance(main, LookupFailure):
            return main
        retrieved_at = self._clock()

        def in_budget() -> bool:
            return self._timing.monotonic() - started < ENRICHMENT_BUDGET_SECONDS

        trips = main[:MAX_ROUTES]
        if in_budget():
            options = {"auto": {"use_tolls": 0.0, "use_highways": 0.0}}
            avoided = await self._routes(
                {**request, "costing_options": options},
                RouteVariant.AVOID_MOTORWAYS_TOLLS,
                timeout=OPTIONAL_TIMEOUT_SECONDS,
            )
            if not isinstance(avoided, LookupFailure) and all(
                materially_different(avoided[0].route, trip.route) for trip in trips
            ):
                trips = [*trips[: MAX_ROUTES - 1], avoided[0]]

        routes: list[Route] = []
        for trip in trips:
            route = trip.route
            if in_budget():
                breakdown, speeds = await self._trace(trip)
                route = replace(route, road_breakdown=breakdown, speed_profile=speeds)
            routes.append(route)
        return RouteResults(tuple(routes), Provenance(PROVIDER_ID, retrieved_at), ATTRIBUTION)

    async def _routes(
        self, payload: dict[str, Any], variant: RouteVariant, *, timeout: float | None = None
    ) -> list[_Trip] | LookupFailure:
        """The requested trip first, then any alternates the provider returned."""
        response = await self._client.request("POST", "/route", payload=payload, timeout=timeout)
        if isinstance(response, LookupFailure):
            return response
        try:
            document = parse_object(response.body)
            if response.status != 200:
                no_route = document.get("error_code") in _NO_ROUTE_ERRORS
                return LookupFailure(
                    LookupFailureReason.NOT_FOUND if no_route else LookupFailureReason.UNAVAILABLE
                )
            trips = [_trip(document.get("trip"), variant)]
            if variant is RouteVariant.RECOMMENDED:
                trips += [
                    _trip(as_object(item).get("trip"), RouteVariant.ALTERNATIVE)
                    for item in as_list(document.get("alternates", []))
                ]
        except MalformedResponseError:
            return LookupFailure(LookupFailureReason.BAD_RESPONSE)
        return trips

    async def _trace(
        self, trip: _Trip
    ) -> tuple[tuple[RoadShare, ...] | None, tuple[SpeedShare, ...] | None]:
        """One ``/trace_attributes`` call for both summaries."""
        if trip.encoded_shape is None:
            return None, None
        response = await self._client.request(
            "POST",
            "/trace_attributes",
            payload={
                "encoded_polyline": trip.encoded_shape,
                "costing": "auto",
                "shape_match": "edge_walk",
                "units": "kilometers",
                "filters": {
                    "action": "include",
                    "attributes": ["edge.length", "edge.road_class", "edge.use", "edge.speed"],
                },
            },
            timeout=OPTIONAL_TIMEOUT_SECONDS,
        )
        if isinstance(response, LookupFailure) or response.status != 200:
            return None, None
        try:
            breakdown = road_breakdown(response.body, trip.length_km)
            return breakdown, speed_profile(response.body, trip.length_km)
        except MalformedResponseError:
            return None, None
