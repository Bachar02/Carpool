import type {
  AssumptionNote,
  ComparisonPosition,
  EvaluationResult,
  Money,
  PresentedRange,
  WarningNote,
} from '../../../api/types';
import type { Powertrain } from '../../../api/lookups';

type TypicalRangeWarning = Extract<WarningNote, { code: 'official_rating_below_typical_range' }>;

/**
 * How the comparison card is presented. Every value comes from the response; this function only
 * decides which backend fields are shown and which explanation accompanies them.
 */
export type ComparisonPresentation =
  /** No advertised price was given. */
  | { kind: 'not_requested' }
  /** Different currencies: nothing is converted or compared (calculation-spec §10.1). */
  | {
      kind: 'not_comparable';
      advertised: Money;
      estimateCurrency: string;
    }
  /**
   * PO decision Q-80 (2026-12-04): a position label is withheld. Shown side by side instead:
   * the advertised price, the presented range and an explanation.
   */
  | {
      kind: 'label_withheld';
      reason: 'official_rating_below_typical_range' | 'plug_in_hybrid' | 'position_missing';
      advertised: Money;
      range: PresentedRange;
      warning?: TypicalRangeWarning;
    }
  /** Normal comparison: the backend's position against the presented range (§10.2). */
  | {
      kind: 'positioned';
      position: ComparisonPosition;
      advertised: Money;
      range: PresentedRange;
    };

export interface ComparisonContext {
  presentation: ComparisonPresentation;
  /** What was done about the official rating, shown next to the comparison (Q-81). */
  ratingNote: AssumptionNote | undefined;
  /** The energy price is zero: the estimate covers only the listed trip expenses (§10.3). */
  showZeroEnergyPriceNote: boolean;
  /** Exclusions and confidence must sit next to an `above_range` label (§10.3). */
  showExclusionsAndConfidence: boolean;
}

const RATING_NOTES: readonly AssumptionNote['code'][] = [
  'official_rating_may_understate',
  'real_world_gap_applied',
  'rating_already_adjusted',
];

/**
 * PRESENTATION RULE, not a calculation (UI preview plan §2, calculation-spec §13.2 item 3).
 *
 * 1. If `warnings` contains `official_rating_below_typical_range`, no position label (below,
 *    within, above) is shown, whatever `comparison.position` says: the rating is probably a
 *    plug-in hybrid figure that includes electric driving, so real consumption may be higher.
 * 2. Whenever the consumption is an official rating, the server's note on how that rating was
 *    treated (corrected, already adjusted, or possibly too low) is shown next to the comparison.
 * 3. An `above_range` label is always accompanied by the exclusions and the confidence level
 *    (also shown when a label is withheld, since the offer is still set against the estimate).
 * 4. When `energy_price_zero` is present, the card explains that only the listed trip expenses
 *    are covered. This reads the warning code; it never compares amounts.
 * 5. If the vehicle the user selected is a plug-in hybrid, the label is withheld too, whatever the
 *    warnings say (conservative rule: the warning does not detect every rating, Q-81).
 */
export function comparisonPresentation(
  result: EvaluationResult,
  powertrain?: Powertrain,
): ComparisonContext {
  const { comparison, warnings, assumptions, estimate } = result;
  const range = estimate.suggested_contribution;
  const safeguard = warnings.find(
    (note): note is TypicalRangeWarning => note.code === 'official_rating_below_typical_range',
  );
  const ratingNote = assumptions.find((note) => RATING_NOTES.includes(note.code));
  const showZeroEnergyPriceNote = warnings.some((note) => note.code === 'energy_price_zero');

  let presentation: ComparisonPresentation;
  if (comparison.status === 'not_requested' || comparison.advertised_price === undefined) {
    presentation = { kind: 'not_requested' };
  } else if (comparison.status === 'not_comparable') {
    presentation = {
      kind: 'not_comparable',
      advertised: comparison.advertised_price,
      estimateCurrency: result.currency,
    };
  } else if (safeguard !== undefined) {
    presentation = {
      kind: 'label_withheld',
      reason: 'official_rating_below_typical_range',
      advertised: comparison.advertised_price,
      range,
      warning: safeguard,
    };
  } else if (powertrain === 'plug_in_hybrid') {
    presentation = {
      kind: 'label_withheld',
      reason: 'plug_in_hybrid',
      advertised: comparison.advertised_price,
      range,
    };
  } else if (comparison.position === undefined) {
    presentation = {
      kind: 'label_withheld',
      reason: 'position_missing',
      advertised: comparison.advertised_price,
      range,
    };
  } else {
    presentation = {
      kind: 'positioned',
      position: comparison.position,
      advertised: comparison.advertised_price,
      range,
    };
  }

  return {
    presentation,
    ratingNote,
    showZeroEnergyPriceNote,
    showExclusionsAndConfidence:
      presentation.kind === 'label_withheld' ||
      (presentation.kind === 'positioned' && presentation.position === 'above_range'),
  };
}
