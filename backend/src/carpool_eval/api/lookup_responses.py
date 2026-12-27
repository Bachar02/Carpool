"""Map port types to the JSON of ``contracts/lookups.openapi.yaml``. Absent data is omitted."""

from __future__ import annotations

from datetime import UTC
from typing import Any

from carpool_eval.ports.providers import (
    Attribution,
    Market,
    Place,
    PlaceResults,
    PriceReference,
    Provenance,
    Route,
    RouteResults,
    VehicleMatch,
    VehicleVariant,
)

type JsonObject = dict[str, Any]


def _present(values: JsonObject) -> JsonObject:
    return {name: value for name, value in values.items() if value is not None}


def _provenance(provenance: Provenance) -> JsonObject:
    moment = provenance.retrieved_at.astimezone(UTC).replace(microsecond=0, tzinfo=None)
    return {"provider_id": provenance.provider_id, "retrieved_at": moment.isoformat() + "Z"}


def _attribution(attribution: Attribution) -> JsonObject:
    return {"text": attribution.text, "url": attribution.url}


def _place(place: Place) -> JsonObject:
    return _present(
        {
            "label": place.label,
            "context": place.context,
            "country_code": place.country_code,
            "location": {"lat": place.location.lat, "lon": place.location.lon},
        }
    )


def places_body(results: PlaceResults) -> JsonObject:
    return {
        "places": [_place(place) for place in results.places],
        "attribution": _attribution(results.attribution),
    }


def _route(number: int, route: Route) -> JsonObject:
    breakdown = None
    if route.road_breakdown is not None:
        breakdown = [
            {
                "category": share.category.value,
                "distance_km": share.distance_km,
                "share_percent": share.share_percent,
            }
            for share in route.road_breakdown
        ]
    speeds = None
    if route.speed_profile is not None:
        speeds = [
            {
                "speed_band": share.speed_band.value,
                "distance_km": share.distance_km,
                "share_percent": share.share_percent,
            }
            for share in route.speed_profile
        ]
    elevation = None
    if route.elevation is not None:
        elevation = {
            "ascent_m": route.elevation.ascent_m,
            "descent_m": route.elevation.descent_m,
        }
    return _present(
        {
            "id": f"route-{number}",
            "variant": route.variant.value,
            "distance": {"value": route.distance_km, "unit": "km"},
            "duration_seconds": route.duration_seconds,
            "geometry": [list(point) for point in route.geometry],
            "road_breakdown": breakdown,
            "speed_profile": speeds,
            "elevation": elevation,
            "has_toll": route.has_toll,
            "has_ferry": route.has_ferry,
        }
    )


def routes_body(results: RouteResults) -> JsonObject:
    return {
        "routes": [_route(number, route) for number, route in enumerate(results.routes, 1)],
        "provenance": _provenance(results.provenance),
        "attribution": _attribution(results.attribution),
    }


def markets_body(markets: tuple[Market, ...]) -> JsonObject:
    return {
        "markets": [
            {
                "id": market.id,
                "dataset_name": market.dataset_name,
                "dataset_url": market.dataset_url,
                "retrieved_on": market.retrieved_on.isoformat(),
            }
            for market in markets
        ]
    }


def _variant(variant: VehicleVariant) -> JsonObject:
    consumption: JsonObject | None = None
    if variant.consumption is not None:
        consumption = {
            "value": variant.consumption.value,
            "unit": variant.consumption.unit.value,
            "basis": "official_rating",
        }
        if variant.consumption.cycle is not None:
            consumption["cycle"] = variant.consumption.cycle.value
        if variant.consumption.phases is not None:
            consumption["phases"] = {
                phase.value: value for phase, value in variant.consumption.phases.items()
            }
    return _present(
        {
            "id": variant.id,
            "label": variant.label,
            "model_year": variant.model_year,
            "powertrain": variant.powertrain.value,
            "energy_type": None if variant.energy_type is None else variant.energy_type.value,
            "consumption": consumption,
            "provenance": _provenance(variant.provenance),
        }
    )


def variants_body(variants: tuple[VehicleVariant, ...]) -> JsonObject:
    return {"variants": [_variant(variant) for variant in variants]}


def matches_body(matches: tuple[VehicleMatch, ...]) -> JsonObject:
    return {"matches": [{"make": match.make, "model": match.model} for match in matches]}


def prices_body(prices: tuple[PriceReference, ...]) -> JsonObject:
    return {
        "prices": [
            _present(
                {
                    "amount": price.amount,
                    "currency": price.currency,
                    "per_unit": price.per_unit.value,
                    "observed_on": price.observed_on.isoformat(),
                    "kind": price.kind.value,
                    "grade": price.grade,
                    "source_name": price.source_name,
                    "source_url": price.source_url,
                    **_provenance(price.provenance),
                }
            )
            for price in prices
        ]
    }
