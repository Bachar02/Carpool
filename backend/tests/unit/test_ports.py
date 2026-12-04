"""The M2 ports are typed stubs: a conforming fake must satisfy them structurally."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime
from fractions import Fraction

from carpool_eval.domain.units import DistanceUnit
from carpool_eval.ports.providers import (
    LookupFailure,
    LookupFailureReason,
    Provenance,
    RouteDistance,
    RouteDistanceProvider,
    RouteQuery,
)


class MockRouter:
    """Synthetic test double (MOCK); not a provider integration."""

    async def route_distance(self, query: RouteQuery) -> RouteDistance | LookupFailure:
        if query.origin == query.destination:
            return LookupFailure(LookupFailureReason.NOT_FOUND)
        return RouteDistance(
            Fraction(350),
            DistanceUnit.KM,
            Provenance("mock_router", datetime(2026, 12, 3, tzinfo=UTC)),
        )


def test_mock_router_satisfies_route_port() -> None:
    provider: RouteDistanceProvider = MockRouter()
    ok = asyncio.run(provider.route_distance(RouteQuery("A", "B")))
    failed = asyncio.run(provider.route_distance(RouteQuery("A", "A")))
    assert isinstance(ok, RouteDistance)
    assert ok.provenance.provider_id == "mock_router"
    assert failed == LookupFailure(LookupFailureReason.NOT_FOUND)
