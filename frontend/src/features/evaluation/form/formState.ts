import type {
  ConsumptionBasis,
  ConsumptionUnit,
  CostSharingMethod,
  DistanceUnit,
  EnergyType,
  EnergyUnit,
  ExpenseKind,
  OfficialCycle,
  OfficialRating,
  ReferenceData,
  SourceKind,
  SpeedProfile,
} from '../../../api/types';
import type { PriceReference, Route, Variant } from '../../../api/lookups';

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
export const OFFICIAL_CYCLES: readonly OfficialCycle[] = ['wltp', 'epa_label'];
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
  /** The selected route's speeds and tolls; they go with its untouched distance only. */
  speedProfile: SpeedProfile | undefined;
  hasToll: boolean | undefined;
  energyType: EnergyType;
  consumptionValue: string;
  consumptionUnit: ConsumptionUnit;
  consumptionSource: ProviderSource | undefined;
  /** No pre-selection: the basis changes the range and the confidence, so the user chooses. */
  consumptionBasis: ConsumptionBasis | null;
  /** Test procedure of an official rating; null when the user does not know it. */
  officialCycle: OfficialCycle | null;
  /** The vehicle's WLTP speed phases, while its rating is untouched. */
  officialPhases: OfficialRating['phases'];
  /** A typed consumption was removed because its unit does not fit the new energy type (shown). */
  consumptionCleared: boolean;
  priceAmount: string;
  /** Empty until chosen or taken from a reference: a currency is never guessed. */
  priceCurrency: string;
  pricePerUnit: EnergyUnit;
  /** `YYYY-MM-DD` from `<input type="date">`, or empty. Sent as is. */
  observedOn: string;
  /** The applied price reference, while untouched. */
  priceReference: PriceReference | undefined;
  /** Currency and unit from before the applied reference; restored when it is cleared. */
  priceBefore: { currency: string; perUnit: EnergyUnit } | undefined;
  /** A typed price was removed because its unit does not fit the new energy type (shown). */
  priceCleared: boolean;
  expenses: ExpenseRow[];
  /** Typed expense amounts were removed because the currency changed (shown). */
  expensesCleared: boolean;
  /** No pre-selection: the number of people sharing is central to the result. */
  occupantCount: OccupantCount | null;
  costSharingMethod: CostSharingMethod;
  advertisedAmount: string;
  /** `null` means "same as the energy-price currency". */
  advertisedCurrency: string | null;
}

/** What a typed distance carries: nothing is known about the road. */
export const NO_ROUTE_FACTS = {
  distanceSource: undefined,
  speedProfile: undefined,
  hasToll: undefined,
} as const;

type RouteFields = Pick<
  FormState,
  'distanceValue' | 'distanceUnit' | 'distanceSource' | 'speedProfile' | 'hasToll'
>;

/** The selected route's figures, copied as exact strings, with their provenance. */
export function routeFields(
  route: Route,
  provenance: { provider_id: string; retrieved_at: string },
): RouteFields {
  const speeds = route.speed_profile;
  return {
    distanceValue: route.distance.value,
    distanceUnit: route.distance.unit,
    distanceSource: { kind: 'provider', ...provenance },
    speedProfile:
      speeds === undefined || speeds.length === 0
        ? undefined
        : speeds.map((band) => ({ speed_band: band.speed_band, distance_km: band.distance_km })),
    hasToll: route.has_toll,
  };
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
    ...NO_ROUTE_FACTS,
    energyType,
    consumptionValue: '',
    consumptionUnit: options.consumptionUnits[0] ?? 'l_per_100km',
    consumptionSource: undefined,
    consumptionBasis: null,
    officialCycle: null,
    officialPhases: undefined,
    consumptionCleared: false,
    priceAmount: '',
    priceCurrency: '',
    pricePerUnit: options.priceUnits[0] ?? 'l',
    observedOn: '',
    priceReference: undefined,
    priceBefore: undefined,
    priceCleared: false,
    expenses: [],
    expensesCleared: false,
    occupantCount: null,
    costSharingMethod: reference.defaults.cost_sharing_method,
    advertisedAmount: '',
    advertisedCurrency: null,
  };
}

/**
 * Changing the energy type keeps each unit that is still valid. Otherwise the unit is reset and a
 * typed consumption (with its basis) or price is removed, never reread in another unit.
 */
export function withEnergyType(
  form: FormState,
  reference: ReferenceData,
  energyType: EnergyType,
): FormState {
  if (form.energyType === energyType) return form;
  const options = energyTypeOptions(reference, energyType);
  // A looked-up price belongs to one energy type, and so does a looked-up consumption figure.
  const cleared = clearVariant(clearReferencePrice(form));
  let next: FormState = { ...cleared, energyType };
  if (!options.consumptionUnits.includes(cleared.consumptionUnit)) {
    next.consumptionUnit = options.consumptionUnits[0] ?? cleared.consumptionUnit;
    if (cleared.consumptionValue.trim() !== '') {
      next = { ...next, consumptionValue: '', consumptionBasis: null, consumptionCleared: true };
    }
  }
  if (options.priceUnits.includes(next.pricePerUnit)) return next;
  const pricePerUnit = options.priceUnits[0] ?? next.pricePerUnit;
  return next.priceAmount.trim() === ''
    ? { ...next, pricePerUnit }
    : { ...next, pricePerUnit, priceAmount: '', observedOn: '', priceCleared: true };
}

export function hasExpenseAmounts(form: FormState): boolean {
  return form.expenses.some((row) => row.amount.trim() !== '');
}

/**
 * Expense amounts are in the price currency. When that currency changes from one to another
 * without the user choosing it in the currency field, typed amounts are removed, not relabelled.
 */
function dropRelabelledExpenses(form: FormState, currency: string): Partial<FormState> {
  if (form.priceCurrency === '' || form.priceCurrency === currency || !hasExpenseAmounts(form)) {
    return {};
  }
  return { expenses: form.expenses.map((row) => ({ ...row, amount: '' })), expensesCleared: true };
}

/**
 * Removes an untouched looked-up price (it no longer applies), with the currency and unit it had
 * set. Typed prices are kept. A typed advertised price keeps the currency it was shown in.
 */
export function clearReferencePrice(form: FormState): FormState {
  if (form.priceReference === undefined) return form;
  const currency = form.priceBefore?.currency ?? form.priceCurrency;
  const pinsAdvertised =
    form.advertisedAmount.trim() !== '' &&
    form.advertisedCurrency === null &&
    currency !== form.priceCurrency;
  return {
    ...form,
    ...dropRelabelledExpenses(form, currency),
    priceAmount: '',
    priceCurrency: currency,
    pricePerUnit: form.priceBefore?.perUnit ?? form.pricePerUnit,
    observedOn: '',
    priceReference: undefined,
    priceBefore: undefined,
    advertisedCurrency: pinsAdvertised ? form.priceCurrency : form.advertisedCurrency,
  };
}

/** Drops an untouched looked-up consumption figure (the vehicle selection no longer holds). */
export function clearVariant(form: FormState): FormState {
  return form.consumptionSource === undefined
    ? form
    : {
        ...form,
        consumptionValue: '',
        consumptionSource: undefined,
        consumptionBasis: null,
        officialCycle: null,
        officialPhases: undefined,
      };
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
  return {
    ...form,
    observedOn,
    ...patch,
    priceReference: undefined,
    priceBefore: undefined,
    priceCleared: false,
  };
}

/**
 * Copies a price reference into the form, only on the user's request. A typed advertised price
 * keeps its own currency, and typed expense amounts in another currency are removed: nothing is
 * relabelled silently.
 */
export function applyPriceReference(form: FormState, reference: PriceReference): FormState {
  const keepsAdvertised =
    form.advertisedAmount.trim() !== '' &&
    form.advertisedCurrency === null &&
    form.priceCurrency !== '' &&
    form.priceCurrency !== reference.currency;
  return {
    ...form,
    ...dropRelabelledExpenses(form, reference.currency),
    priceBefore:
      form.priceReference === undefined
        ? { currency: form.priceCurrency, perUnit: form.pricePerUnit }
        : form.priceBefore,
    priceCleared: false,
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
    officialCycle: null,
    officialPhases: undefined,
    consumptionCleared: false,
  };
  const rating = variant.energy_type === undefined ? undefined : variant.consumption;
  const unit = energyTypeOptions(reference, base.energyType).consumptionUnits.find(
    (candidate) => candidate === rating?.unit,
  );
  if (rating === undefined || unit === undefined) return empty;
  return {
    ...base,
    consumptionCleared: false,
    consumptionValue: rating.value,
    consumptionUnit: unit,
    consumptionBasis: 'official_rating',
    officialCycle: rating.cycle ?? null,
    officialPhases: rating.phases,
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
