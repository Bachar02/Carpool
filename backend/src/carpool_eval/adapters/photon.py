"""Place search through Photon (``GET /api/``), a fair-use public service (ADR-0010)."""

from __future__ import annotations

import re
from decimal import Decimal
from typing import Any, Final

from carpool_eval.adapters.http import (
    MalformedResponseError,
    ProviderClient,
    as_list,
    as_number,
    as_object,
    as_string,
    parse_object,
)
from carpool_eval.ports.providers import (
    Attribution,
    Coordinate,
    LookupFailure,
    LookupFailureReason,
    Place,
    PlaceResults,
    SearchLanguage,
)

MAX_PLACES: Final = 6
MAX_RESPONSE_BYTES: Final = 256 * 1024
_MAX_TEXT: Final = 200
_COUNTRY_CODE: Final = re.compile(r"[A-Z]{2}")
ATTRIBUTION: Final = Attribution(
    "Search: Photon by komoot. Data © OpenStreetMap contributors",
    "https://www.openstreetmap.org/copyright",
)


def format_degrees(value: Decimal) -> str:
    """At most 7 decimals (about 1 cm), plain notation, no trailing zeros, no ``-0``."""
    text = f"{value:.7f}".rstrip("0").rstrip(".")
    return "0" if text == "-0" else text


def _optional_text(properties: dict[str, Any], name: str) -> str | None:
    value = properties.get(name)
    if value is None:
        return None
    return as_string(value).strip()[:_MAX_TEXT] or None


def _is_area_boundary(feature: object) -> bool:
    """An administrative boundary (``osm_key`` ``boundary``): its point is a representative point
    of the whole area, which can lie far from the town of the same name (Photon ranked the Ariana
    governorate, whose point is about 12 km north of Ariana town, first for "Ariana")."""
    properties = as_object(as_object(feature).get("properties"))
    return properties.get("osm_key") == "boundary"


def _place(feature: object) -> Place | None:
    item = as_object(feature)
    geometry = as_object(item.get("geometry"))
    position = as_list(geometry.get("coordinates"))
    if geometry.get("type") != "Point" or len(position) != 2:
        raise MalformedResponseError("expected a point")
    location = Coordinate(
        lat=format_degrees(as_number(position[1], -90, 90)),
        lon=format_degrees(as_number(position[0], -180, 180)),
    )
    properties = as_object(item.get("properties"))
    label = _optional_text(properties, "name")
    if label is None:
        street = _optional_text(properties, "street")
        number = _optional_text(properties, "housenumber")
        label = " ".join(part for part in (number, street) if part) if street else None
    if label is None:
        return None  # nothing to show the user
    parts: list[str] = []
    for name in ("city", "county", "state", "country"):
        text = _optional_text(properties, name)
        if text is not None and text != label and text not in parts:
            parts.append(text)
    code = (_optional_text(properties, "countrycode") or "").upper()
    return Place(
        label=label,
        location=location,
        context=", ".join(parts) or None,
        country_code=code if _COUNTRY_CODE.fullmatch(code) else None,
    )


class PhotonPlaceSearch:
    def __init__(self, client: ProviderClient) -> None:
        self._client = client

    async def search(
        self, query: str, language: SearchLanguage, near: Coordinate | None = None
    ) -> PlaceResults | LookupFailure:
        """Places best first. ``near`` becomes Photon's soft location bias (``lat``/``lon``).
        Administrative boundaries are moved after other places, keeping Photon's order otherwise.
        """
        params = {"q": query, "limit": str(MAX_PLACES), "lang": language.value}
        if near is not None:
            params |= {"lat": near.lat, "lon": near.lon}
        response = await self._client.request("GET", "/api/", params=params)
        if isinstance(response, LookupFailure):
            return response
        if response.status != 200:
            return LookupFailure(LookupFailureReason.UNAVAILABLE)
        try:
            features = as_list(parse_object(response.body).get("features"))[:MAX_PLACES]
            ranked = sorted(features, key=_is_area_boundary)  # stable: False first
            places = [_place(feature) for feature in ranked]
        except MalformedResponseError:
            return LookupFailure(LookupFailureReason.BAD_RESPONSE)
        return PlaceResults(tuple(p for p in places if p is not None), ATTRIBUTION)
