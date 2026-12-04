"""Cost-sharing methods (calculation-spec §7).

``occupant_count`` is the total number of people in the vehicle including the driver
(2–8, decision D12). The method is always explicit; the API never defaults it.
"""

from __future__ import annotations

from enum import StrEnum

from carpool_eval.domain.errors import InvalidInputError
from carpool_eval.domain.limits import OCCUPANT_COUNT_MAX, OCCUPANT_COUNT_MIN


class CostSharingMethod(StrEnum):
    EQUAL_INCLUDING_DRIVER = "equal_including_driver"
    EQUAL_PASSENGERS_ONLY = "equal_passengers_only"


DEFAULT_COST_SHARING_METHOD = CostSharingMethod.EQUAL_INCLUDING_DRIVER
"""UI pre-selection approved by the product owner (2026-12-03). The API never applies it."""


def cost_sharing_divisor(occupant_count: int, method: CostSharingMethod) -> int:
    """Number of people who share the trip expenses. Always ≥ 1 for valid occupancy."""
    if not OCCUPANT_COUNT_MIN <= occupant_count <= OCCUPANT_COUNT_MAX:
        raise InvalidInputError("occupant_count must be within the approved range")
    if method is CostSharingMethod.EQUAL_PASSENGERS_ONLY:
        return occupant_count - 1
    return occupant_count


OCCUPANT_COUNT_SCENARIOS: tuple[int, ...] = tuple(range(OCCUPANT_COUNT_MIN, OCCUPANT_COUNT_MAX + 1))
"""Rows of ``estimate.contribution_by_occupant_count``: 2…8, ascending (§8)."""
