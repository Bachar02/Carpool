"""Use cases: evaluate an offer and serve reference data.

The application layer owns the clock: it truncates "now" to whole seconds in UTC once per
request, so validation (the future-date rule) and the evaluation use the same instant
(calculation-spec §11.1). The domain never reads a clock.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime

from carpool_eval.domain.currency_table import CurrencyTable
from carpool_eval.domain.evaluation import Evaluation, evaluate
from carpool_eval.domain.inputs import EvaluationInput
from carpool_eval.domain.limits import METHODOLOGY_VERSION
from carpool_eval.domain.reference import ReferenceData, build_reference_data

type Clock = Callable[[], datetime]


def system_clock() -> datetime:
    return datetime.now(UTC)


@dataclass(frozen=True, slots=True)
class EvaluationService:
    currencies: CurrencyTable
    clock: Clock = system_clock
    _reference: ReferenceData = field(init=False)

    def __post_init__(self) -> None:
        object.__setattr__(
            self, "_reference", build_reference_data(self.currencies, METHODOLOGY_VERSION)
        )

    def now(self) -> datetime:
        """The evaluation instant: aware UTC, truncated to whole seconds."""
        moment = self.clock()
        if moment.tzinfo is None:
            raise ValueError("the clock must return timezone-aware datetimes")
        return moment.astimezone(UTC).replace(microsecond=0)

    def evaluate(self, evaluation: EvaluationInput, evaluated_at: datetime) -> Evaluation:
        return evaluate(evaluation, evaluated_at=evaluated_at, currencies=self.currencies)

    def reference(self) -> ReferenceData:
        return self._reference
