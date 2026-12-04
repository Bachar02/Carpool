"""Encoded-polyline decoding and simplification. Drawing data only: floats are intended."""

from __future__ import annotations

from typing import Final

from carpool_eval.adapters.http import MalformedResponseError

type Point = tuple[float, float]  # (longitude, latitude)

_SCALE: Final = 1_000_000  # Valhalla encodes six decimals
_MAX_SHIFT: Final = 35
_PRE_DECIMATION_LIMIT: Final = 50_000


def decode_polyline(encoded: str) -> list[Point]:
    values: list[int] = []
    result = shift = 0
    for char in encoded:
        chunk = ord(char) - 63
        if not 0 <= chunk < 64 or shift > _MAX_SHIFT:
            raise MalformedResponseError("invalid polyline")
        result |= (chunk & 0x1F) << shift
        shift += 5
        if chunk < 0x20:
            values.append(~(result >> 1) if result & 1 else result >> 1)
            result = shift = 0
    if shift or len(values) % 2:
        raise MalformedResponseError("truncated polyline")
    points: list[Point] = []
    lat = lon = 0
    for index in range(0, len(values), 2):
        lat += values[index]
        lon += values[index + 1]
        if abs(lat) > 90 * _SCALE or abs(lon) > 180 * _SCALE:
            raise MalformedResponseError("coordinate out of range")
        points.append((lon / _SCALE, lat / _SCALE))
    return points


def _offset_squared(point: Point, start: Point, end: Point) -> float:
    """Squared planar distance from ``point`` to the segment, in degrees."""
    dx, dy = end[0] - start[0], end[1] - start[1]
    length = dx * dx + dy * dy
    t = 0.0
    if length:
        t = max(0.0, min(1.0, ((point[0] - start[0]) * dx + (point[1] - start[1]) * dy) / length))
    ex, ey = point[0] - start[0] - t * dx, point[1] - start[1] - t * dy
    return ex * ex + ey * ey


def _douglas_peucker(points: list[Point], tolerance: float) -> list[Point]:
    keep = {0, len(points) - 1}
    stack = [(0, len(points) - 1)]
    while stack:
        first, last = stack.pop()
        worst, index = tolerance * tolerance, -1
        for i in range(first + 1, last):
            offset = _offset_squared(points[i], points[first], points[last])
            if offset > worst:
                worst, index = offset, i
        if index >= 0:
            keep.add(index)
            stack += [(first, index), (index, last)]
    return [points[i] for i in sorted(keep)]


def simplify(points: list[Point], max_points: int) -> tuple[Point, ...]:
    """At most ``max_points``, keeping both ends; tolerance starts near 10 m and doubles."""
    if len(points) > _PRE_DECIMATION_LIMIT:  # bound the work on extreme inputs
        step = len(points) // _PRE_DECIMATION_LIMIT + 1
        points = [*points[:-1:step], points[-1]]
    tolerance = 0.0001
    result = _douglas_peucker(points, tolerance)
    while len(result) > max_points:
        tolerance *= 2
        result = _douglas_peucker(result, tolerance)
    return tuple(result)
