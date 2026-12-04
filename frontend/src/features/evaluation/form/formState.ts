import type {
  ConsumptionBasis,
  ConsumptionUnit,
  CostSharingMethod,
  DistanceUnit,
  EnergyType,
  EnergyUnit,
  ExpenseKind,
  ReferenceData,
  SourceKind,
} from '../../../api/types';
import type { PriceReference, Variant } from '../../../api/lookups';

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

const DEFAULT_ENERGY_TYPE: EnergyType = 'gasoline';

/** A looked-up value the user has not edited (contract `Source` with kind `provider`). */
export interface ProviderSource {
  kind: Extract<SourceKind, 'provider'>;
  provider_id: string;
  retrieved_at: string;
}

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
  /** Set only while the value is an untouched looked-up one; otherwise user-entered. */
  distanceSource: ProviderSource | undefined;
  energyType: EnergyType;
  consumptionValue: string;
  consumptionUnit: ConsumptionUnit;
  consumptionSource: ProviderSource | undefined;
  /** No pre-selection: the basis changes the range and the confidence, so the user chooses. */
  consumptionBasis: ConsumptionBasis | null;
  priceAmount: string;
  /** Empty until chosen or taken from a reference: a currency is never guessed. */
  priceCurrency: string;
  pricePerUnit: EnergyUnit;
  /** `YYYY-MM-DD` from `<input type="date">`, or empty. Sent as is. */
  observedOn: string;
  /** The applied price reference, while untouched. */
  priceReference: PriceReference | undefined;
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
  return {
    distanceValue: '',
    distanceUnit: 'km',
    distanceSource: undefined,
    energyType,
    consumptionValue: '',
    consumptionUnit: options.consumptionUnits[0] ?? 'l_per_100km',
    consumptionSource: undefined,
    consumptionBasis: null,
    priceAmount: '',
    priceCurrency: '',
    pricePerUnit: options.priceUnits[0] ?? 'l',
    observedOn: '',
    priceReference: undefined,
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
  // A looked-up price belongs to one energy type, and so does a looked-up consumption figure.
  const cleared = clearVariant(clearReferencePrice(form));
  return {
    ...cleared,
    energyType,
    consumptionUnit: options.consumptionUnits[0] ?? form.consumptionUnit,
    pricePerUnit: options.priceUnits[0] ?? form.pricePerUnit,
  };
}

/** Removes an untouched looked-up price (it no longer applies). Typed prices are kept. */
export function clearReferencePrice(form: FormState): FormState {
  return form.priceReference === undefined
    ? form
    : { ...form, priceAmount: '', observedOn: '', priceReference: undefined };
}

/** Drops an untouched looked-up consumption figure (the vehicle selection no longer holds). */
export function clearVariant(form: FormState): FormState {
  return form.consumptionSource === undefined
    ? form
    : { ...form, consumptionValue: '', consumptionSource: undefined, consumptionBasis: null };
}

/**
 * A user edit of the price makes it user-entered. The reference's observation date does not
 * describe the user's own figure, so it is dropped (unless the date is what they edit).
 */
export function editPrice(
  form: FormState,
  patch: Partial<Pick<FormState, 'priceAmount' | 'priceCurrency' | 'pricePerUnit' | 'observedOn'>>,
): FormState {
  const observedOn = form.priceReference === undefined ? form.observedOn : '';
  return { ...form, observedOn, ...patch, priceReference: undefined };
}

/**
 * Copies a price reference into the form, only on the user's request. A typed advertised price
 * keeps its own currency: it is never relabelled silently.
 */
export function applyPriceReference(form: FormState, reference: PriceReference): FormState {
  const keepsAdvertised =
    form.advertisedAmount.trim() !== '' &&
    form.advertisedCurrency === null &&
    form.priceCurrency !== '' &&
    form.priceCurrency !== reference.currency;
  return {
    ...form,
    priceAmount: reference.amount,
    priceCurrency: reference.currency,
    pricePerUnit: reference.per_unit,
    observedOn: reference.observed_on,
    priceReference: reference,
    advertisedCurrency: keepsAdvertised ? form.priceCurrency : form.advertisedCurrency,
  };
}

/**
 * Copies what the vehicle dataset gives. Anything it does not give is left empty for the user,
 * never filled with a guess.
 */
export function applyVariant(
  form: FormState,
  reference: ReferenceData,
  variant: Variant,
): FormState {
  const base = clearVariant(
    variant.energy_type === undefined ? form : withEnergyType(form, reference, variant.energy_type),
  );
  const empty = {
    ...base,
    consumptionValue: '',
    consumptionSource: undefined,
    consumptionBasis: null,
  };
  const rating = variant.energy_type === undefined ? undefined : variant.consumption;
  const unit = energyTypeOptions(reference, base.energyType).consumptionUnits.find(
    (candidate) => candidate === rating?.unit,
  );
  if (rating === undefined || unit === undefined) return empty;
  return {
    ...base,
    consumptionValue: rating.value,
    consumptionUnit: unit,
    consumptionBasis: 'official_rating',
    consumptionSource: { kind: 'provider', ...variant.provenance },
  };
}

/** The currency the advertised price will be sent in. */
export function effectiveAdvertisedCurrency(form: FormState): string {
  return form.advertisedCurrency ?? form.priceCurrency;
}

export function newExpenseRow(): ExpenseRow {
  return { id: crypto.randomUUID(), kind: 'toll', amount: '' };
}
