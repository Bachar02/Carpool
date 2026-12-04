import { FormattedMessage, useIntl } from 'react-intl';
import type { LookupApi, PriceEnergyType, PriceReference } from '../../api/lookups';
import { createRegionNamer } from '../../format';
import { ENERGY_UNIT_PER_MESSAGES } from '../evaluation/presentation/messageIds';
import { Value, useFormat } from '../evaluation/presentation/useFormat';
import { LookupError, LookupLoading } from '../lookup/LookupStatus';
import { useLookup } from '../lookup/useLookup';

/**
 * Dated reference prices for the departure country. Nothing is applied until the user asks, and a
 * change of currency is spelled out first: amounts are never converted.
 */
export function PriceSuggestions({
  api,
  country,
  energyType,
  currentCurrency,
  hasExpenses,
  applied,
  onApply,
}: {
  api: LookupApi;
  country: string | undefined;
  energyType: PriceEnergyType;
  currentCurrency: string;
  /** Expense amounts have been typed: say what using a price does to them. */
  hasExpenses: boolean;
  applied: PriceReference | undefined;
  onApply: (reference: PriceReference) => void;
}) {
  const intl = useIntl();
  const fmt = useFormat();
  const prices = useLookup(country === undefined ? null : `${country}:${energyType}`, (signal) =>
    country === undefined
      ? Promise.resolve({ kind: 'aborted' } as const)
      : api.getEnergyPrices(country, energyType, signal),
  );

  if (country === undefined) {
    return (
      <p className="field__hint">
        <FormattedMessage id="price.noCountry" />
      </p>
    );
  }
  if (prices.status === 'loading' || prices.status === 'idle') {
    return <LookupLoading id="price.loading" />;
  }
  if (prices.status === 'failed') {
    return (
      <LookupError reason={prices.reason} onRetry={prices.retry}>
        <span className="field__hint">
          <FormattedMessage id="price.manual" />
        </span>
      </LookupError>
    );
  }
  const countryName = <bdi>{createRegionNamer(intl.locale)(country) ?? country}</bdi>;
  if (prices.data.prices.length === 0) {
    return (
      <p className="callout callout--info" role="status">
        <FormattedMessage id="price.none" values={{ country: countryName }} />
      </p>
    );
  }
  return (
    <ul className="suggestions">
      {prices.data.prices.map((price) => {
        const inUse =
          applied?.provider_id === price.provider_id &&
          applied.grade === price.grade &&
          applied.amount === price.amount &&
          applied.currency === price.currency;
        const switches = currentCurrency !== '' && currentCurrency !== price.currency;
        return (
          <li key={`${price.provider_id}:${price.grade ?? ''}:${price.kind}`} className="found">
            <p className="found__sub">
              <FormattedMessage
                id={price.kind === 'regulated' ? 'price.kind.regulated' : 'price.kind.average'}
                values={{ country: countryName }}
              />
              {price.grade === undefined ? null : (
                <>
                  {' · '}
                  <bdi>{price.grade}</bdi>
                </>
              )}
            </p>
            <p className="found__value">
              <FormattedMessage
                id="provenance.pricePer"
                values={{
                  amount: fmt.money(price),
                  unit: <FormattedMessage id={ENERGY_UNIT_PER_MESSAGES[price.per_unit]} />,
                }}
              />
            </p>
            {/*
              No age is computed here (no client clock or threshold; the evaluation judges age),
              so the date is prominent and every reference says it may be outdated.
            */}
            <p className="found__observed">
              <FormattedMessage
                id="price.observed"
                values={{ date: fmt.date(price.observed_on) }}
              />
            </p>
            <p className="found__sub">
              <FormattedMessage
                id={
                  price.kind === 'regulated'
                    ? 'price.mayBeOutdated.regulated'
                    : 'price.mayBeOutdated.average'
                }
              />
            </p>
            <p className="found__source">
              <FormattedMessage
                id="price.source"
                values={{
                  source: (
                    <a href={price.source_url} target="_blank" rel="noreferrer">
                      <bdi>{price.source_name}</bdi>
                    </a>
                  ),
                }}
              />
            </p>
            {switches && !inUse ? (
              <p className="found__warning">
                <FormattedMessage
                  id="price.switchesCurrency"
                  values={{
                    to: <Value>{price.currency}</Value>,
                    from: <Value>{currentCurrency}</Value>,
                  }}
                />
                {hasExpenses ? (
                  <>
                    {' '}
                    <FormattedMessage id="price.clearsExpenses" />
                  </>
                ) : null}
              </p>
            ) : null}
            {currentCurrency === '' && hasExpenses && !inUse ? (
              <p className="found__warning">
                <FormattedMessage
                  id="price.labelsExpenses"
                  values={{ to: <Value>{price.currency}</Value> }}
                />
              </p>
            ) : null}
            <div className="found__actions">
              {inUse ? (
                <span className="badge badge--accent" role="status">
                  <FormattedMessage id="price.inUse" />
                </span>
              ) : (
                <button
                  type="button"
                  className="button button--secondary"
                  onClick={() => {
                    onApply(price);
                  }}
                >
                  <FormattedMessage id="price.use" />
                </button>
              )}
            </div>
          </li>
        );
      })}
    </ul>
  );
}
