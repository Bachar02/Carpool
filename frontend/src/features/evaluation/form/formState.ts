import type {
  ConsumptionBasis,
  ConsumptionUnit,
  CostSharingMethod,
  DistanceUnit,
  EnergyType,
  EnergyUnit,
  ExpenseKind,
  ReferenceData,
} from '../../../api/types';

/**
 * Occupant counts offered by the form, INCLUDING the driver (calculation-spec §7, decision D12),
 * with the matching passenger count written out literally: the client never computes
 * `occupants - 1`. The server remains the authority on the accepted range.
 */
export const OCCUPANT_OPTIONS = [
  { occupantCount: 2, passengerCount: 1 },
  { occupantCount: 3, passengerCount: 2 },
  { occupantCount: 4, passengerCount: 3 },
  { occupantCount: 5, passengerCount: 4 },
  { occupantCount: 6, passengerCount: 5 },
  { occupantCount: 7, passengerCount: 6 },
  { occupantCount: 8, passengerCount: 7 },
] as const;

export type OccupantCount = (typeof OCCUPANT_OPTIONS)[number]['occupantCount'];

export const DISTANCE_UNITS: readonly DistanceUnit[] = ['km', 'mi'];
export const EXPENSE_KINDS: readonly ExpenseKind[] = ['toll', 'parking', 'ferry', 'other'];

/**
 * Display numbers for expense rows ("Expense 1", ...), written out so that the UI does not add 1
 * to an index. Rows beyond this list are shown without a number.
 */
export const EXPENSE_ROW_NUMBERS = ['1', '2', '3', '4', '5', '6', '7', '8', '9', '10'] as const;

/** Pre-selected currency. A neutral default only: the user's country is never guessed. */
export const DEFAULT_CURRENCY = 'EUR';
const DEFAULT_ENERGY_TYPE: EnergyType = 'gasoline';

export interface ExpenseRow {
  /** Stable React key; never sent. */
  id: string;
  kind: ExpenseKind;
  /** Exactly as typed; trimmed when the request is built. */
  amount: string;
}

/**
 * Everything the user has entered, as strings exactly as typed. Nothing is parsed or validated
 * numerically on the client; the server validates the request.
 */
export interface FormState {
  distanceValue: string;
  distanceUnit: DistanceUnit;
  energyType: EnergyType;
  consumptionValue: string;
  consumptionUnit: ConsumptionUnit;
  /** No pre-selection: the basis changes the range and the confidence, so the user chooses. */
  consumptionBasis: ConsumptionBasis | null;
  priceAmount: string;
  priceCurrency: string;
  pricePerUnit: EnergyUnit;
  /** `YYYY-MM-DD` from `<input type="date">`, or empty. Sent as is. */
  observedOn: string;
  expenses: ExpenseRow[];
  /** No pre-selection: the number of people sharing is central to the result. */
  occupantCount: OccupantCount | null;
  costSharingMethod: CostSharingMethod;
  advertisedAmount: string;
  /** `null` means "same as the energy-price currency". */
  advertisedCurrency: string | null;
}

export interface EnergyTypeOptions {
  consumptionUnits: readonly ConsumptionUnit[];
  priceUnits: readonly EnergyUnit[];
}

export function energyTypeOptions(
  reference: ReferenceData,
  energyType: EnergyType,
): EnergyTypeOptions {
  const entry = reference.energy_types.find((item) => item.energy_type === energyType);
  return {
    consumptionUnits: entry?.consumption_units ?? [],
    priceUnits: entry?.price_units ?? [],
  };
}

export function createInitialFormState(reference: ReferenceData): FormState {
  const energyType =
    reference.energy_types.find((item) => item.energy_type === DEFAULT_ENERGY_TYPE)?.energy_type ??
    reference.energy_types[0]?.energy_type ??
    DEFAULT_ENERGY_TYPE;
  const options = energyTypeOptions(reference, energyType);
  const currency =
    reference.currencies.find((item) => item.code === DEFAULT_CURRENCY)?.code ??
    reference.currencies[0]?.code ??
    DEFAULT_CURRENCY;
  return {
    distanceValue: '',
    distanceUnit: 'km',
    energyType,
    consumptionValue: '',
    consumptionUnit: options.consumptionUnits[0] ?? 'l_per_100km',
    consumptionBasis: null,
    priceAmount: '',
    priceCurrency: currency,
    pricePerUnit: options.priceUnits[0] ?? 'l',
    observedOn: '',
    expenses: [],
    occupantCount: null,
    costSharingMethod: reference.defaults.cost_sharing_method,
    advertisedAmount: '',
    advertisedCurrency: null,
  };
}

/** Changing the energy type resets both units to the first ones valid for that type. */
export function withEnergyType(
  form: FormState,
  reference: ReferenceData,
  energyType: EnergyType,
): FormState {
  if (form.energyType === energyType) return form;
  const options = energyTypeOptions(reference, energyType);
  return {
    ...form,
    energyType,
    consumptionUnit: options.consumptionUnits[0] ?? form.consumptionUnit,
    pricePerUnit: options.priceUnits[0] ?? form.pricePerUnit,
  };
}

/** The currency the advertised price will be sent in. */
export function effectiveAdvertisedCurrency(form: FormState): string {
  return form.advertisedCurrency ?? form.priceCurrency;
}

export function newExpenseRow(): ExpenseRow {
  return { id: crypto.randomUUID(), kind: 'toll', amount: '' };
}
