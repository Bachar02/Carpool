import type { FieldError } from '../../../api/types';

/**
 * Form fields that can carry an error. Expense rows use their array index as a string, exactly as
 * it appears in the server's JSON Pointer (never parsed into a number).
 */
export type FieldKey =
  | 'distanceValue'
  | 'distanceUnit'
  | 'energyType'
  | 'consumptionValue'
  | 'consumptionUnit'
  | 'consumptionBasis'
  | 'officialCycle'
  | 'priceAmount'
  | 'priceCurrency'
  | 'pricePerUnit'
  | 'observedOn'
  | 'expenses'
  | `expense.${string}.kind`
  | `expense.${string}.amount`
  | 'occupantCount'
  | 'costSharingMethod'
  | 'advertisedAmount'
  | 'advertisedCurrency';

/**
 * Request locations (RFC 6901 pointers) and the field that shows their errors. A pointer maps to
 * the most specific matching prefix (parents are listed before children); e.g. `/trip/distance/source/kind` is shown on the
 * distance value, because the source is not something the user edits.
 */
const POINTER_PREFIXES: readonly (readonly [string, FieldKey])[] = [
  ['/trip', 'distanceValue'],
  ['/trip/distance', 'distanceValue'],
  ['/trip/distance/value', 'distanceValue'],
  ['/trip/distance/unit', 'distanceUnit'],
  ['/vehicle', 'energyType'],
  ['/vehicle/energy_type', 'energyType'],
  ['/vehicle/consumption', 'consumptionValue'],
  ['/vehicle/consumption/value', 'consumptionValue'],
  ['/vehicle/consumption/unit', 'consumptionUnit'],
  ['/vehicle/consumption_basis', 'consumptionBasis'],
  ['/vehicle/official_rating', 'officialCycle'],
  ['/vehicle/official_rating/phases', 'consumptionValue'],
  ['/energy_price', 'priceAmount'],
  ['/energy_price/amount', 'priceAmount'],
  ['/energy_price/currency', 'priceCurrency'],
  ['/energy_price/per_unit', 'pricePerUnit'],
  ['/energy_price/observed_on', 'observedOn'],
  ['/additional_expenses', 'expenses'],
  ['/occupancy', 'occupantCount'],
  ['/occupancy/occupant_count', 'occupantCount'],
  ['/occupancy/cost_sharing_method', 'costSharingMethod'],
  ['/advertised_price', 'advertisedAmount'],
  ['/advertised_price/amount', 'advertisedAmount'],
  ['/advertised_price/currency', 'advertisedCurrency'],
];

/** `/additional_expenses/{index}/...`; RFC 6901 array indices have no leading zeros. */
const EXPENSE_ITEM_POINTER = /^\/additional_expenses\/(0|[1-9][0-9]*)(\/.*)?$/;

function matchesPrefix(pointer: string, prefix: string): boolean {
  return pointer === prefix || pointer.startsWith(`${prefix}/`);
}

/** Maps a server error pointer to the form field that shows it, or undefined if none does. */
export function fieldForPointer(pointer: string): FieldKey | undefined {
  const item = EXPENSE_ITEM_POINTER.exec(pointer);
  if (item !== null) {
    const index = item[1] ?? '';
    const rest = item[2] ?? '';
    // The expense currency is the energy-price currency, shown next to the amount.
    return matchesPrefix(rest, '/kind') ? `expense.${index}.kind` : `expense.${index}.amount`;
  }
  // The table lists every parent before its children, so the last match is the most specific.
  let best: FieldKey | undefined;
  for (const [prefix, key] of POINTER_PREFIXES) {
    if (matchesPrefix(pointer, prefix)) best = key;
  }
  return best;
}

/** DOM id of the control that receives focus for a field (error-summary links target it). */
export function fieldDomId(key: FieldKey): string {
  return `field-${key.replaceAll('.', '-')}`;
}

export function fieldErrorDomId(key: FieldKey): string {
  return `${fieldDomId(key)}-error`;
}

export interface MappedErrors {
  /** At most one error per field (the first one received). */
  byField: Partial<Record<FieldKey, FieldError>>;
  /** Errors whose pointer matches no field: shown in the summary only. */
  unmapped: FieldError[];
  /** Every error with its field, in the order received (for the summary). */
  ordered: { key: FieldKey | undefined; error: FieldError }[];
}

export function mapFieldErrors(errors: readonly FieldError[]): MappedErrors {
  const byField: Partial<Record<FieldKey, FieldError>> = {};
  const unmapped: FieldError[] = [];
  const ordered: MappedErrors['ordered'] = [];
  for (const error of errors) {
    const key = fieldForPointer(error.pointer);
    ordered.push({ key, error });
    if (key === undefined) {
      unmapped.push(error);
    } else {
      byField[key] ??= error;
    }
  }
  return { byField, unmapped, ordered };
}

export const NO_ERRORS: MappedErrors = { byField: {}, unmapped: [], ordered: [] };
