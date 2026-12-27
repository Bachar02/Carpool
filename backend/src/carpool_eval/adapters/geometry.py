"""Encoded-polyline decoding and simplification. Drawing data only: floats are intended."""

from __future__ import annotations

import heapq
import math
from typing import Final

from carpool_eval.adapters.http import MalformedResponseError

type Point = tuple[float, float]  # (longitude, latitude)

_SCALE: Final = 1_000_000  # Valhalla encodes six decimals
_MAX_SHIFT: Final = 35
_PRE_DECIMATION_LIMIT: Final = 10_000
# About 10 m off a 100 m chord, in square degrees: smaller detail is invisible on the map.
_MIN_AREA: Final = 5e-8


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


def _triangle_area(first: Point, middle: Point, last: Point) -> float:
    """Area of the triangle, in square degrees (planar; drawing only)."""
    return (
        abs(
            (middle[0] - first[0]) * (last[1] - first[1])
            - (last[0] - first[0]) * (middle[1] - first[1])
        )
        / 2
    )


def _visvalingam(points: list[Point], max_points: int, min_area: float) -> list[Point]:
    """Visvalingam-Whyatt with a heap: O(n log n) for any input shape (review SEC-01; the
    earlier repeated Douglas-Peucker was quadratic on zigzags). Removes the point with the
    smallest effective area while that area is below ``min_area`` or too many points remain.
    Both ends are always kept."""
    count = len(points)
    if count <= 2:
        return list(points)
    previous = list(range(-1, count - 1))
    following = list(range(1, count + 1))
    removed = [False] * count
    area = [math.inf] * count

    def triangle(index: int) -> float:
        return _triangle_area(points[previous[index]], points[index], points[following[index]])

    heap: list[tuple[float, int]] = []
    for index in range(1, count - 1):
        area[index] = triangle(index)
        heap.append((area[index], index))
    heapq.heapify(heap)
    remaining = count
    while heap:
        smallest, index = heapq.heappop(heap)
        if removed[index] or smallest != area[index]:
            continue  # stale entry
        if smallest >= min_area and remaining <= max_points:
            break
        removed[index] = True
        remaining -= 1
        before, after = previous[index], following[index]
        following[before], previous[after] = after, before
        for neighbour in (before, after):
            if 0 < neighbour < count - 1:
                # Never below the removed point's area, so the order stays monotonic.
                area[neighbour] = max(triangle(neighbour), smallest)
                heapq.heappush(heap, (area[neighbour], neighbour))
    return [point for index, point in enumerate(points) if not removed[index]]


def simplify(points: list[Point], max_points: int) -> tuple[Point, ...]:
    """At most ``max_points``, keeping both ends. Points that barely change the line (a few
    metres) are dropped even when fewer remain."""
    if len(points) > _PRE_DECIMATION_LIMIT:  # bound the work on extreme inputs
        step = len(points) // _PRE_DECIMATION_LIMIT + 1
        points = [*points[:-1:step], points[-1]]
    return tuple(_visvalingam(points, max(max_points, 2), _MIN_AREA))
