import { useId, useMemo, type SyntheticEvent, type ReactNode, type Ref } from 'react';
import { FormattedMessage, useIntl } from 'react-intl';
import type {
  ConsumptionBasis,
  ConsumptionUnit,
  CostSharingMethod,
  DistanceUnit,
  EnergyType,
  EnergyUnit,
  ExpenseKind,
  FieldError,
  OfficialCycle,
  ReferenceData,
} from '../../../api/types';
import type { LookupApi, Route } from '../../../api/lookups';
import { FOCUS_LANDING } from '../../lookup/LookupStatus';
import { PriceSuggestions } from '../../price/PriceSuggestions';
import { VehiclePicker, type VehicleSelection } from '../../vehicle/VehiclePicker';
import { createCurrencyNamer, formatApproxKm } from '../../../format';
import { updateThenFocus } from '../../../ui/dom';
import {
  BASIS_MESSAGES,
  CONSUMPTION_UNIT_MESSAGES,
  CYCLE_MESSAGES,
  DISTANCE_UNIT_MESSAGES,
  ENERGY_TYPE_MESSAGES,
  ENERGY_UNIT_PER_MESSAGES,
  EXPENSE_KIND_MESSAGES,
  METHOD_MESSAGES,
} from '../presentation/messageIds';
import { Value, useFormat } from '../presentation/useFormat';
import { ChoiceGroup, InlineError, SelectField, TextField, type SelectOption } from './controls';
import { ErrorSummary } from './ErrorSummary';
import { fieldDomId, fieldErrorDomId, type FieldKey, type MappedErrors } from './fields';
import {
  DISTANCE_UNITS,
  EXPENSE_KINDS,
  EXPENSE_ROW_NUMBERS,
  OCCUPANT_OPTIONS,
  OFFICIAL_CYCLES,
  applyPriceReference,
  applyVariant,
  clearVariant,
  editPrice,
  effectiveAdvertisedCurrency,
  energyTypeOptions,
  hasExpenseAmounts,
  newExpenseRow,
  withEnergyType,
  type FormState,
  type OccupantCount,
} from './formState';

export interface EvaluationFormProps {
  reference: ReferenceData;
  form: FormState;
  /** Applies an edit; `touched` lists the fields whose errors the edit resolves. */
  onEdit: (update: (form: FormState) => FormState, touched: readonly FieldKey[]) => void;
  errors: MappedErrors;
  errorSummaryRef: Ref<HTMLDivElement>;
  onSubmit: () => void;
  submitting: boolean;
  hasResult: boolean;
  /** Submission status shown next to the submit button (e.g. a failure alert). */
  status?: ReactNode;
  lookups: LookupApi | null;
  /** `manual`: the user types the distance; otherwise it is the selected route's. */
  trip: {
    manual: boolean;
    route: Route | undefined;
    onManual: () => void;
    onDistanceChange: (patch: Partial<Pick<FormState, 'distanceValue' | 'distanceUnit'>>) => void;
  };
  /** ISO country of the departure place, for price references. */
  country: string | undefined;
  vehicle: VehicleSelection;
  onVehicle: (vehicle: VehicleSelection) => void;
}

/**
 * Currency codes to offer, always including the one in use: a select whose value is missing from
 * its options would show another currency than the one that is sent.
 */
function withCurrent(reference: ReferenceData, current: string): string[] {
  const codes = reference.currencies.map(({ code }) => code);
  return current === '' || codes.includes(current) ? codes : [current, ...codes];
}

/** A titled group of fields: the title sits beside the fields when there is room. */
function Section({ id, title, children }: { id: string; title: string; children: ReactNode }) {
  return (
    <section className="form-section" aria-labelledby={id}>
      <h3 className="form-section__title" id={id} tabIndex={-1} {...FOCUS_LANDING}>
        <FormattedMessage id={title} />
      </h3>
      <div className="form-section__fields">{children}</div>
    </section>
  );
}

export function EvaluationForm({
  reference,
  form,
  onEdit,
  errors,
  errorSummaryRef,
  onSubmit,
  submitting,
  hasResult,
  status,
  lookups,
  trip,
  country,
  vehicle,
  onVehicle,
}: EvaluationFormProps) {
  const intl = useIntl();
  const fmt = useFormat();
  const ids = useId();
  const t = (id: string) => intl.formatMessage({ id });
  const typical = reference.consumption_units.find((entry) => entry.unit === form.consumptionUnit);
  // The server sends no limits with a rejected consumption value, so show the accepted range of
  // the selected unit from the reference data (a lookup; the typical range in the hint differs).
  const withAcceptedRange = (error: FieldError): FieldError =>
    typical !== undefined &&
    error === errors.byField.consumptionValue &&
    error.code === 'value_out_of_range' &&
    error.params === undefined
      ? { ...error, params: { min: typical.hard_min, max: typical.hard_max } }
      : error;
  const shownErrors: MappedErrors = {
    ...errors,
    byField:
      errors.byField.consumptionValue === undefined
        ? errors.byField
        : {
            ...errors.byField,
            consumptionValue: withAcceptedRange(errors.byField.consumptionValue),
          },
    ordered: errors.ordered.map(({ key, error }) => ({ key, error: withAcceptedRange(error) })),
  };
  const err = shownErrors.byField;

  const { variant } = vehicle;
  const vehicleErrors =
    err.energyType !== undefined ||
    err.consumptionValue !== undefined ||
    err.consumptionUnit !== undefined ||
    err.consumptionBasis !== undefined ||
    err.officialCycle !== undefined;
  // The figures are shown when the user must or wants to give them.
  const showFigures =
    lookups === null ||
    vehicle.mode === 'manual' ||
    vehicle.override ||
    vehicleErrors ||
    (variant !== null && (variant.consumption === undefined || variant.energy_type === undefined));
  const routeHasToll = !trip.manual && trip.route?.has_toll === true;
  const hasToll = form.expenses.some((row) => row.kind === 'toll');

  const currencyOptions: SelectOption[] = useMemo(() => {
    const name = createCurrencyNamer(intl.locale);
    return withCurrent(reference, form.priceCurrency).map((code) => {
      const display = name(code);
      return {
        value: code,
        label:
          display === undefined
            ? code
            : intl.formatMessage({ id: 'form.currency.option' }, { code, name: display }),
      };
    });
  }, [reference, form.priceCurrency, intl]);

  const { consumptionUnits, priceUnits } = energyTypeOptions(reference, form.energyType);
  const selectedOccupancy = OCCUPANT_OPTIONS.find(
    (option) => option.occupantCount === form.occupantCount,
  );
  const maxExpenses = reference.bounds.max_additional_expenses;
  const atExpenseLimit = form.expenses.length === maxExpenses;

  const handleSubmit = (event: SyntheticEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!submitting) onSubmit();
  };

  const set =
    <K extends keyof FormState>(key: K, touched: FieldKey) =>
    (value: FormState[K]) => {
      onEdit((current) => ({ ...current, [key]: value }), [touched]);
    };
  /** Any edit of a vehicle figure makes the consumption user-entered. */
  const setFigure =
    <K extends 'consumptionValue' | 'consumptionUnit' | 'consumptionBasis' | 'officialCycle'>(
      key: K,
    ) =>
    (value: FormState[K]) => {
      // Keep the fields open while the user is typing, even once a server error clears.
      if (!vehicle.override) onVehicle({ ...vehicle, override: true });
      onEdit(
        (current) => ({
          ...current,
          [key]: value,
          // The vehicle's speed phases describe its own rating, not the user's figure.
          consumptionSource: undefined,
          officialPhases: undefined,
          consumptionCleared: false,
        }),
        [key, 'officialCycle'],
      );
    };
  const setPrice = <K extends 'priceAmount' | 'priceCurrency' | 'pricePerUnit' | 'observedOn'>(
    key: K,
    value: FormState[K],
  ) => {
    onEdit((current) => editPrice(current, { [key]: value }), [key]);
  };

  return (
    <form className="evaluation-form" noValidate onSubmit={handleSubmit} aria-busy={submitting}>
      <ErrorSummary errors={shownErrors} ref={errorSummaryRef} />

      <p className="form-intro">
        <FormattedMessage id="form.intro" />
      </p>

      {/* Distance: from the route, or typed by the user */}
      <Section id={`${ids}-trip`} title="form.section.trip">
        {trip.manual ? (
          <TextField
            fieldKey="distanceValue"
            label={<FormattedMessage id="form.distance.label" />}
            value={form.distanceValue}
            onChange={(value) => {
              trip.onDistanceChange({ distanceValue: value });
            }}
            error={err.distanceValue}
            decimal
            hint={
              <FormattedMessage
                id="form.distance.hint"
                values={{ max: fmt.decimal(reference.bounds.max_distance_km) }}
              />
            }
            secondaryErrors={[{ fieldKey: 'distanceUnit', error: err.distanceUnit }]}
            adornment={
              <SelectField
                fieldKey="distanceUnit"
                label={<FormattedMessage id="form.distance.unit" />}
                hideLabel
                value={form.distanceUnit}
                options={DISTANCE_UNITS.map((unit) => ({
                  value: unit,
                  label: t(DISTANCE_UNIT_MESSAGES[unit]),
                }))}
                onChange={(value) => {
                  trip.onDistanceChange({ distanceUnit: value as DistanceUnit });
                }}
                error={err.distanceUnit}
                className="select-field--unit"
              />
            }
          />
        ) : (
          <div className="recap" id={fieldDomId('distanceValue')} tabIndex={-1}>
            {trip.route === undefined ? (
              <p>
                <FormattedMessage id="form.distance.noRoute" />
              </p>
            ) : (
              <p>
                <FormattedMessage
                  id="form.distance.fromRoute"
                  values={{
                    distance: (
                      <Value>{formatApproxKm(trip.route.distance.value, intl.locale)}</Value>
                    ),
                  }}
                />
              </p>
            )}
            <InlineError fieldKey="distanceValue" error={err.distanceValue} />
            <button type="button" className="link-button" onClick={trip.onManual}>
              <FormattedMessage id="journey.manual.instead" />
            </button>
          </div>
        )}
      </Section>

      {/* Vehicle */}
      <Section id={`${ids}-vehicle`} title="form.section.vehicle">
        {lookups === null ? null : (
          <VehiclePicker
            api={lookups}
            selection={vehicle}
            overridden={form.consumptionSource === undefined}
            onChange={(next, variantChanged) => {
              if (next.override && !vehicle.override) {
                // "Use my own figure" disappears; the figure it opens is where to go next.
                updateThenFocus(() => {
                  onVehicle(next);
                }, fieldDomId('consumptionValue'));
              } else {
                onVehicle(next);
              }
              if (!variantChanged) return;
              const chosen = next.variant;
              onEdit(
                (current) =>
                  chosen === null
                    ? clearVariant(current)
                    : applyVariant(current, reference, chosen),
                ['energyType', 'consumptionValue', 'consumptionUnit', 'consumptionBasis'],
              );
            }}
          />
        )}
        {showFigures ? (
          <>
            <ChoiceGroup<EnergyType>
              fieldKey="energyType"
              name={`${ids}-energy-type`}
              legend={<FormattedMessage id="form.energyType.label" />}
              variant="segmented"
              value={form.energyType}
              options={reference.energy_types.map(({ energy_type: energyType }) => ({
                value: energyType,
                label: <FormattedMessage id={ENERGY_TYPE_MESSAGES[energyType]} />,
              }))}
              onChange={(energyType) => {
                onEdit(
                  (current) => withEnergyType(current, reference, energyType),
                  ['energyType', 'consumptionUnit', 'pricePerUnit'],
                );
              }}
              error={err.energyType}
            />
            <div role="status">
              {form.consumptionCleared ? (
                <p className="callout callout--warning">
                  <FormattedMessage id="form.consumption.cleared" />
                </p>
              ) : null}
            </div>
            <TextField
              fieldKey="consumptionValue"
              label={<FormattedMessage id="form.consumption.label" />}
              value={form.consumptionValue}
              onChange={setFigure('consumptionValue')}
              error={err.consumptionValue}
              decimal
              hint={
                typical === undefined ? undefined : (
                  <FormattedMessage
                    id="form.consumption.hint"
                    values={{
                      min: fmt.decimal(typical.typical_min),
                      max: fmt.decimal(typical.typical_max),
                      unit: (
                        <FormattedMessage id={CONSUMPTION_UNIT_MESSAGES[form.consumptionUnit]} />
                      ),
                    }}
                  />
                )
              }
              secondaryErrors={[{ fieldKey: 'consumptionUnit', error: err.consumptionUnit }]}
              adornment={
                <SelectField
                  fieldKey="consumptionUnit"
                  label={<FormattedMessage id="form.consumption.unit" />}
                  hideLabel
                  value={form.consumptionUnit}
                  options={consumptionUnits.map((unit) => ({
                    value: unit,
                    label: t(CONSUMPTION_UNIT_MESSAGES[unit]),
                  }))}
                  onChange={(value) => {
                    setFigure('consumptionUnit')(value as ConsumptionUnit);
                  }}
                  error={err.consumptionUnit}
                  className="select-field--unit"
                />
              }
            />
            <ChoiceGroup<ConsumptionBasis>
              fieldKey="consumptionBasis"
              name={`${ids}-basis`}
              legend={<FormattedMessage id="form.basis.label" />}
              variant="cards"
              value={form.consumptionBasis}
              options={reference.consumption_bases.map((entry) => ({
                value: entry.basis,
                label: <FormattedMessage id={BASIS_MESSAGES[entry.basis].label} />,
                help: (
                  <>
                    <FormattedMessage id={BASIS_MESSAGES[entry.basis].help} />{' '}
                    <span className="choice__meta">
                      <FormattedMessage
                        id="form.basis.band"
                        values={{
                          lower: fmt.decimal(entry.lower_pct),
                          upper: fmt.decimal(entry.upper_pct),
                        }}
                      />
                    </span>
                  </>
                ),
              }))}
              onChange={setFigure('consumptionBasis')}
              error={err.consumptionBasis}
            />
            {form.consumptionBasis === 'official_rating' ? (
              <div className="field">
                <SelectField
                  fieldKey="officialCycle"
                  label={<FormattedMessage id="field.officialCycle" />}
                  value={form.officialCycle ?? ''}
                  options={[
                    { value: '', label: t('cycle.unknown') },
                    ...OFFICIAL_CYCLES.map((cycle) => ({
                      value: cycle,
                      label: t(CYCLE_MESSAGES[cycle]),
                    })),
                  ]}
                  onChange={(value) => {
                    setFigure('officialCycle')(value === '' ? null : (value as OfficialCycle));
                  }}
                  error={err.officialCycle}
                />
                <InlineError fieldKey="officialCycle" error={err.officialCycle} />
                <p className="field__hint">
                  <FormattedMessage id="form.cycle.hint" />
                </p>
              </div>
            ) : null}
          </>
        ) : null}
      </Section>

      {/* Energy price */}
      <Section id={`${ids}-price`} title="form.section.price">
        {lookups === null ? null : (
          <PriceSuggestions
            api={lookups}
            country={country}
            energyType={form.energyType}
            currentCurrency={form.priceCurrency}
            hasExpenses={hasExpenseAmounts(form)}
            applied={form.priceReference}
            onApply={(price) => {
              // The button becomes an "in use" badge: focus the price it filled in.
              updateThenFocus(() => {
                onEdit(
                  (current) => applyPriceReference(current, price),
                  ['priceAmount', 'priceCurrency', 'pricePerUnit', 'observedOn'],
                );
              }, fieldDomId('priceAmount'));
            }}
          />
        )}
        <div role="status">
          {form.priceCleared ? (
            <p className="callout callout--warning">
              <FormattedMessage id="form.price.cleared" />
            </p>
          ) : null}
        </div>
        <TextField
          fieldKey="priceAmount"
          label={<FormattedMessage id="form.price.label" />}
          value={form.priceAmount}
          onChange={(value) => {
            setPrice('priceAmount', value);
          }}
          error={err.priceAmount}
          decimal
          hint={<FormattedMessage id="form.price.hint" />}
          secondaryErrors={[
            { fieldKey: 'priceCurrency', error: err.priceCurrency },
            { fieldKey: 'pricePerUnit', error: err.pricePerUnit },
          ]}
          prefix={form.priceCurrency === '' ? undefined : <bdi>{form.priceCurrency}</bdi>}
        />
        <div className="field-pair">
          <SelectField
            fieldKey="priceCurrency"
            label={<FormattedMessage id="form.price.currency" />}
            value={form.priceCurrency}
            options={[{ value: '', label: t('form.currency.choose') }, ...currencyOptions]}
            onChange={(value) => {
              setPrice('priceCurrency', value);
            }}
            error={err.priceCurrency}
          />
          <SelectField
            fieldKey="pricePerUnit"
            label={<FormattedMessage id="form.price.perUnit" />}
            value={form.pricePerUnit}
            options={priceUnits.map((unit) => ({
              value: unit,
              label: t(ENERGY_UNIT_PER_MESSAGES[unit]),
            }))}
            onChange={(value) => {
              setPrice('pricePerUnit', value as EnergyUnit);
            }}
            error={err.pricePerUnit}
          />
        </div>
        <TextField
          fieldKey="observedOn"
          type="date"
          optional
          label={<FormattedMessage id="form.observedOn.label" />}
          value={form.observedOn}
          onChange={(value) => {
            setPrice('observedOn', value);
          }}
          error={err.observedOn}
          hint={<FormattedMessage id="form.observedOn.hint" />}
          className="field--date"
        />
      </Section>

      {/* Occupancy */}
      <Section id={`${ids}-occupancy`} title="form.section.occupancy">
        <ChoiceGroup<OccupantCount>
          fieldKey="occupantCount"
          name={`${ids}-occupants`}
          legend={<FormattedMessage id="form.occupants.label" />}
          variant="segmented"
          value={form.occupantCount}
          options={OCCUPANT_OPTIONS.map((option) => ({
            value: option.occupantCount,
            label: (
              <FormattedMessage
                id="form.occupants.option"
                values={{ count: option.occupantCount }}
              />
            ),
          }))}
          onChange={set('occupantCount', 'occupantCount')}
          error={err.occupantCount}
          hint={
            // The live region stays mounted so that the first choice is announced too.
            <span aria-live="polite">
              {selectedOccupancy === undefined ? (
                <FormattedMessage id="form.occupants.choose" />
              ) : (
                <FormattedMessage
                  id="form.occupants.passengers"
                  values={{ passenger_count: selectedOccupancy.passengerCount }}
                />
              )}
            </span>
          }
        />
        <ChoiceGroup<CostSharingMethod>
          fieldKey="costSharingMethod"
          name={`${ids}-method`}
          legend={<FormattedMessage id="form.method.label" />}
          variant="cards"
          value={form.costSharingMethod}
          options={(['equal_including_driver', 'equal_passengers_only'] as const).map((method) => ({
            value: method,
            label: <FormattedMessage id={METHOD_MESSAGES[method].label} />,
            help: <FormattedMessage id={METHOD_MESSAGES[method].help} />,
            badge:
              method === reference.defaults.cost_sharing_method ? (
                <span className="tag">
                  <FormattedMessage id="form.method.default" />
                </span>
              ) : undefined,
          }))}
          onChange={set('costSharingMethod', 'costSharingMethod')}
          error={err.costSharingMethod}
        />
      </Section>

      {/* Other trip expenses (optional, collapsible) */}
      <Section id={`${ids}-expenses`} title="form.section.expenses">
        <p className="field__hint">
          <FormattedMessage
            id="form.expenses.intro"
            values={{
              currency:
                form.priceCurrency === '' ? (
                  t('form.currency.notChosen')
                ) : (
                  <bdi>{form.priceCurrency}</bdi>
                ),
            }}
          />
        </p>
        {routeHasToll && !hasToll ? (
          <div className="callout callout--warning">
            <p>
              <FormattedMessage id="form.expenses.routeHasToll" />
            </p>
          </div>
        ) : null}
        <div role="status">
          {form.expensesCleared ? (
            <p className="callout callout--warning">
              <FormattedMessage id="form.expenses.cleared" />
            </p>
          ) : null}
        </div>
        <InlineError fieldKey="expenses" error={err.expenses} />
        <ol
          className="expenses__list"
          hidden={form.expenses.length === 0 && err.expenses === undefined}
          id={fieldDomId('expenses')}
          tabIndex={-1}
          aria-describedby={err.expenses === undefined ? undefined : fieldErrorDomId('expenses')}
        >
          {form.expenses.map((row, index) => {
            const position = String(index);
            const number = EXPENSE_ROW_NUMBERS[index];
            const kindKey: FieldKey = `expense.${position}.kind`;
            const amountKey: FieldKey = `expense.${position}.amount`;
            const updateRow = (patch: Partial<typeof row>, touched: FieldKey) => {
              onEdit(
                (current) => ({
                  ...current,
                  expensesCleared: false,
                  expenses: current.expenses.map((item) =>
                    item.id === row.id ? { ...item, ...patch } : item,
                  ),
                }),
                [touched],
              );
            };
            return (
              <li className="expense-row" key={row.id}>
                <p className="expense-row__title">
                  {number === undefined ? (
                    <FormattedMessage id="form.expenses.rowUnnumbered" />
                  ) : (
                    <FormattedMessage id="form.expenses.row" values={{ number }} />
                  )}
                </p>
                <div className="expense-row__fields">
                  <SelectField
                    fieldKey={kindKey}
                    label={<FormattedMessage id="form.expenses.kind" />}
                    value={row.kind}
                    options={EXPENSE_KINDS.map((kind) => ({
                      value: kind,
                      label: t(EXPENSE_KIND_MESSAGES[kind]),
                    }))}
                    onChange={(value) => {
                      updateRow({ kind: value as ExpenseKind }, kindKey);
                    }}
                    error={err[kindKey]}
                  />
                  <TextField
                    fieldKey={amountKey}
                    label={<FormattedMessage id="form.expenses.amount" />}
                    value={row.amount}
                    onChange={(value) => {
                      updateRow({ amount: value }, amountKey);
                    }}
                    error={err[amountKey]}
                    secondaryErrors={[{ fieldKey: kindKey, error: err[kindKey] }]}
                    decimal
                    prefix={<bdi>{form.priceCurrency}</bdi>}
                  />
                  <button
                    type="button"
                    className="button button--ghost expense-row__remove"
                    aria-label={
                      number === undefined
                        ? t('form.expenses.remove')
                        : intl.formatMessage({ id: 'form.expenses.removeLabel' }, { number })
                    }
                    onClick={() => {
                      // The row and its button go: continue from "Add an expense".
                      updateThenFocus(() => {
                        onEdit(
                          (current) => ({
                            ...current,
                            expensesCleared: false,
                            expenses: current.expenses.filter((item) => item.id !== row.id),
                          }),
                          // Row indices shift: drop every expense error.
                          Object.keys(err).filter(
                            (key): key is FieldKey =>
                              key === 'expenses' || key.startsWith('expense.'),
                          ),
                        );
                      }, `${ids}-expenses-add`);
                    }}
                  >
                    <FormattedMessage id="form.expenses.remove" />
                  </button>
                </div>
              </li>
            );
          })}
        </ol>
        {atExpenseLimit ? (
          <p className="field__hint">
            <FormattedMessage
              id="form.expenses.limit"
              values={{ max: fmt.decimal(String(maxExpenses)) }}
            />
          </p>
        ) : (
          <button
            type="button"
            id={`${ids}-expenses-add`}
            className="button button--secondary"
            onClick={() => {
              // Continue in the new row (this button is gone once the limit is reached).
              updateThenFocus(
                () => {
                  onEdit(
                    (current) => ({
                      ...current,
                      expenses: [...current.expenses, newExpenseRow()],
                    }),
                    ['expenses'],
                  );
                },
                fieldDomId(`expense.${String(form.expenses.length)}.kind`),
              );
            }}
          >
            <FormattedMessage
              id={hasToll || !routeHasToll ? 'form.expenses.add' : 'form.expenses.addToll'}
            />
          </button>
        )}
      </Section>

      {/* Advertised price (optional) */}
      <Section id={`${ids}-advertised`} title="form.section.advertised">
        <TextField
          fieldKey="advertisedAmount"
          optional
          label={<FormattedMessage id="form.advertised.label" />}
          value={form.advertisedAmount}
          onChange={set('advertisedAmount', 'advertisedAmount')}
          error={err.advertisedAmount}
          decimal
          hint={<FormattedMessage id="form.advertised.hint" />}
          secondaryErrors={[{ fieldKey: 'advertisedCurrency', error: err.advertisedCurrency }]}
          adornment={
            <SelectField
              fieldKey="advertisedCurrency"
              label={<FormattedMessage id="field.advertisedCurrency" />}
              hideLabel
              value={effectiveAdvertisedCurrency(form)}
              options={[
                { value: '', label: t('form.currency.chooseShort') },
                ...withCurrent(reference, effectiveAdvertisedCurrency(form)).map((code) => ({
                  value: code,
                  label: code,
                })),
              ]}
              onChange={set('advertisedCurrency', 'advertisedCurrency')}
              error={err.advertisedCurrency}
              className="select-field--unit"
            />
          }
        />
      </Section>

      <div className="form-actions">
        {status}
        <button
          type="submit"
          className="button button--primary button--large"
          aria-disabled={submitting}
        >
          {submitting ? (
            <>
              <span className="spinner" aria-hidden="true" />
              <FormattedMessage id="form.submitting" />
            </>
          ) : (
            <FormattedMessage id={hasResult ? 'form.submit.update' : 'form.submit'} />
          )}
        </button>
      </div>
    </form>
  );
}
