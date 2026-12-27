import { useId, useRef, type Ref } from 'react';
import { flushSync } from 'react-dom';
import { FormattedMessage, useIntl } from 'react-intl';
import type { LookupApi, Market, Powertrain, Variant, VehiclesData } from '../../api/lookups';
import { createRegionNamer } from '../../format';
import { fieldDomId } from '../evaluation/form/fields';
import { CONSUMPTION_UNIT_MESSAGES, lookup } from '../evaluation/presentation/messageIds';
import { useFormat } from '../evaluation/presentation/useFormat';
import { LookupError, LookupLoading } from '../lookup/LookupStatus';
import { useLookup, type LookupState } from '../lookup/useLookup';
import { VehicleSearch } from './VehicleSearch';

export interface VehicleSelection {
  mode: 'lookup' | 'manual';
  market: string;
  make: string;
  model: string;
  variant: Variant | null;
  /** Dataset of the selected market, for attribution. */
  dataset: Market | null;
  /** The user asked to replace the retrieved figure. */
  override: boolean;
}

export const NO_VEHICLE: VehicleSelection = {
  mode: 'lookup',
  market: '',
  make: '',
  model: '',
  variant: null,
  dataset: null,
  override: false,
};

const POWERTRAIN_MESSAGES: Readonly<Record<Powertrain, string>> = {
  petrol: 'powertrain.petrol',
  diesel: 'powertrain.diesel',
  lpg: 'powertrain.lpg',
  electric: 'powertrain.electric',
  hybrid: 'powertrain.hybrid',
  plug_in_hybrid: 'powertrain.plug_in_hybrid',
};

type Browse = LookupState<VehiclesData> & { retry: () => void };

function PickerSelect({
  label,
  value,
  options,
  disabled,
  onChange,
  ref,
}: {
  ref?: Ref<HTMLSelectElement>;
  label: string;
  value: string;
  options: readonly { value: string; label: string }[];
  disabled: boolean;
  onChange: (value: string) => void;
}) {
  const id = useId();
  const intl = useIntl();
  return (
    <div className="select-field">
      <label className="field__label" htmlFor={id}>
        {label}
      </label>
      <select
        ref={ref}
        id={id}
        className="select"
        value={value}
        disabled={disabled}
        onChange={(event) => {
          onChange(event.target.value);
        }}
      >
        <option value="">{intl.formatMessage({ id: 'vehicle.choose' })}</option>
        {options.map((option) => (
          <option key={option.value} value={option.value}>
            {option.label}
          </option>
        ))}
      </select>
    </div>
  );
}

function useBrowse(api: LookupApi, query: Record<string, string> | null): Browse {
  return useLookup(query === null ? null : JSON.stringify(query), (signal) =>
    api.browseVehicles(query ?? {}, signal),
  );
}

export function VehiclePicker({
  api,
  selection,
  onChange,
  overridden,
}: {
  api: LookupApi;
  selection: VehicleSelection;
  /** `variantChanged`: the retrieved figure must be (re)applied or dropped. */
  onChange: (next: VehicleSelection, variantChanged: boolean) => void;
  /** The consumption in the form is the user's own, not the retrieved one. */
  overridden: boolean;
}) {
  const intl = useIntl();
  const fmt = useFormat();
  const rootRef = useRef<HTMLDivElement>(null);
  const marketRef = useRef<HTMLSelectElement>(null);
  const { mode, market, make, model, variant, dataset } = selection;

  /**
   * Switching between the catalogue and manual entry replaces the button that was used: focus the
   * consumption field the user now has to fill in, or the market select (the section heading while
   * the catalogue is still loading), rather than losing focus to the page (WCAG 2.4.3).
   */
  const switchMode = (next: VehicleSelection, target: () => HTMLElement | null) => {
    const section = rootRef.current?.closest('section');
    flushSync(() => {
      onChange(next, true);
    });
    const element = target();
    if (element !== null && !element.matches(':disabled')) element.focus();
    else section?.querySelector<HTMLElement>('[data-focus-landing]')?.focus();
  };
  const on = mode === 'lookup';
  const markets = useBrowse(api, on ? {} : null);
  const makes = useBrowse(api, on && market !== '' ? { market } : null);
  const models = useBrowse(api, on && make !== '' ? { market, make } : null);
  const variants = useBrowse(api, on && model !== '' ? { market, make, model } : null);

  if (mode === 'manual') {
    return (
      <div className="vehicle-picker" ref={rootRef}>
        <p className="field__hint">
          <FormattedMessage id="vehicle.manual.note" />
        </p>
        <button
          type="button"
          className="link-button"
          onClick={() => {
            switchMode(NO_VEHICLE, () => marketRef.current);
          }}
        >
          <FormattedMessage id="vehicle.search.instead" />
        </button>
      </div>
    );
  }

  const regionName = createRegionNamer(intl.locale);
  const marketList = markets.status === 'ok' ? (markets.data.markets ?? []) : [];
  const variantList = variants.status === 'ok' ? (variants.data.variants ?? []) : [];
  const names = (state: Browse, key: 'makes' | 'models') =>
    state.status === 'ok'
      ? (state.data[key] ?? []).map((name) => ({ value: name, label: name }))
      : [];
  const manualButton = (
    <button
      type="button"
      className="link-button"
      onClick={() => {
        switchMode({ ...NO_VEHICLE, mode: 'manual' }, () =>
          document.getElementById(fieldDomId('consumptionValue')),
        );
      }}
    >
      <FormattedMessage id="vehicle.manual.enter" />
    </button>
  );
  const failure = [markets, makes, models, variants].find((state) => state.status === 'failed');
  const loading = [markets, makes, models, variants].some((state) => state.status === 'loading');
  const empty =
    (markets.status === 'ok' && marketList.length === 0) ||
    (variants.status === 'ok' && variantList.length === 0);
  const select = (patch: Partial<VehicleSelection>) => {
    onChange({ ...selection, variant: null, override: false, ...patch }, true);
  };
  const rating = variant?.energy_type === undefined ? undefined : variant.consumption;
  const unitId = lookup<string, string>(CONSUMPTION_UNIT_MESSAGES, rating?.unit ?? '');

  return (
    <div className="vehicle-picker" ref={rootRef}>
      <div className="vehicle-picker__grid">
        <PickerSelect
          ref={marketRef}
          label={intl.formatMessage({ id: 'vehicle.market' })}
          value={market}
          disabled={marketList.length === 0}
          options={marketList.map((entry) => ({
            value: entry.id,
            label: regionName(entry.id) ?? entry.id,
          }))}
          onChange={(value) => {
            select({
              market: value,
              make: '',
              model: '',
              dataset: marketList.find((entry) => entry.id === value) ?? null,
            });
          }}
        />
        <VehicleSearch
          key={market}
          api={api}
          market={market}
          picked={{ make, model }}
          onPick={(match) => {
            // Make and model only: the version is always the user's explicit choice.
            select({ make: match.make, model: match.model });
          }}
        />
        <PickerSelect
          label={intl.formatMessage({ id: 'vehicle.make' })}
          value={make}
          disabled={makes.status !== 'ok'}
          options={names(makes, 'makes')}
          onChange={(value) => {
            select({ make: value, model: '' });
          }}
        />
        <PickerSelect
          label={intl.formatMessage({ id: 'vehicle.model' })}
          value={model}
          disabled={models.status !== 'ok'}
          options={names(models, 'models')}
          onChange={(value) => {
            select({ model: value });
          }}
        />
        <PickerSelect
          label={intl.formatMessage({ id: 'vehicle.variant' })}
          value={variant?.id ?? ''}
          disabled={variantList.length === 0}
          options={variantList.map((entry) => ({ value: entry.id, label: entry.label }))}
          onChange={(value) => {
            select({ variant: variantList.find((entry) => entry.id === value) ?? null });
          }}
        />
      </div>
      {market === '' && marketList.length > 0 ? (
        <p className="field__hint">
          <FormattedMessage id="vehicle.market.hint" />
        </p>
      ) : null}
      {loading ? <LookupLoading id="vehicle.loading" /> : null}
      {failure?.status === 'failed' ? (
        <LookupError reason={failure.reason} onRetry={failure.retry}>
          {manualButton}
        </LookupError>
      ) : null}
      {empty ? (
        <p className="callout callout--info" role="status">
          <FormattedMessage id="vehicle.empty" />
        </p>
      ) : null}

      {variant === null ? null : (
        <div className="found" role="status">
          <p className="found__title">
            <bdi>
              {make} {model}
            </bdi>
          </p>
          <p className="found__sub">
            <bdi>{variant.label}</bdi> ·{' '}
            <FormattedMessage id={POWERTRAIN_MESSAGES[variant.powertrain]} />
          </p>
          {rating === undefined ? (
            <p className="found__warning">
              <FormattedMessage
                id={
                  variant.energy_type === undefined
                    ? 'vehicle.unsupportedEnergy'
                    : 'vehicle.noConsumption'
                }
              />
            </p>
          ) : (
            <>
              <p className="found__value">
                <FormattedMessage
                  id="quantity.withUnit"
                  values={{
                    value: fmt.decimal(rating.value),
                    unit: unitId === undefined ? rating.unit : <FormattedMessage id={unitId} />,
                  }}
                />
              </p>
              <p className="found__sub">
                <FormattedMessage
                  id={
                    rating.cycle === undefined ? 'vehicle.rating' : `vehicle.rating.${rating.cycle}`
                  }
                />
              </p>
              {overridden ? (
                <p className="found__warning">
                  <FormattedMessage id="vehicle.overridden" />
                </p>
              ) : null}
            </>
          )}
          {dataset === null ? null : (
            <p className="found__source">
              <FormattedMessage
                id="vehicle.source"
                values={{
                  dataset: (
                    <a href={dataset.dataset_url} target="_blank" rel="noreferrer">
                      <bdi>{dataset.dataset_name}</bdi>
                    </a>
                  ),
                  date: fmt.date(dataset.retrieved_on),
                }}
              />
            </p>
          )}
          {variant.powertrain === 'plug_in_hybrid' ? (
            <p className="found__warning">
              <FormattedMessage id="vehicle.plugInHybrid" />
            </p>
          ) : null}
          {rating === undefined ? null : (
            <div className="found__actions">
              {selection.override && overridden ? (
                <button
                  type="button"
                  className="button button--secondary"
                  onClick={() => {
                    onChange({ ...selection, override: false }, true);
                  }}
                >
                  <FormattedMessage id="vehicle.restore" />
                </button>
              ) : selection.override ? null : (
                <button
                  type="button"
                  className="button button--secondary"
                  onClick={() => {
                    onChange({ ...selection, override: true }, false);
                  }}
                >
                  <FormattedMessage id="vehicle.override" />
                </button>
              )}
            </div>
          )}
        </div>
      )}
      {failure === undefined ? manualButton : null}
    </div>
  );
}
