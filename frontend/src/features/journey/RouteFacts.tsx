import { FormattedMessage, useIntl } from 'react-intl';
import type { Route } from '../../api/lookups';
import {
  barSegments,
  formatApproxKm,
  formatApproxMetres,
  formatApproxPercent,
  formatDuration,
} from '../../format';
import { Value } from '../evaluation/presentation/useFormat';

const SPEED_MESSAGES = {
  under_30: 'speed.under_30',
  '30_to_60': 'speed.30_to_60',
  '60_to_90': 'speed.60_to_90',
  over_90: 'speed.over_90',
} as const;

/** Distance, modelled duration and any elevation / toll / ferry facts the provider gave. */
export function RouteFacts({ route }: { route: Route }) {
  const { locale } = useIntl();
  return (
    <span className="route-facts">
      <span className="route-facts__main">
        <span className="route-facts__duration">
          <Value>{formatDuration(route.duration_seconds, locale)}</Value>
        </span>
        <span className="route-facts__distance">
          <Value>{formatApproxKm(route.distance.value, locale)}</Value>
        </span>
      </span>
      <span className="route-facts__flags">
        {route.has_toll === true ? (
          <span className="tag">
            <FormattedMessage id="route.toll" />
          </span>
        ) : null}
        {route.has_ferry === true ? (
          <span className="tag">
            <FormattedMessage id="route.ferry" />
          </span>
        ) : null}
        {route.elevation === undefined ? null : (
          <span className="tag">
            <FormattedMessage
              id="route.elevation"
              values={{
                up: <Value>{formatApproxMetres(route.elevation.ascent_m, locale)}</Value>,
                down: <Value>{formatApproxMetres(route.elevation.descent_m, locale)}</Value>,
              }}
            />
          </span>
        )}
      </span>
    </span>
  );
}

/**
 * Modelled speeds along the route (the router's road speeds, not traffic): a share bar in SVG
 * attributes with a text legend. Says so when the provider gave none.
 */
export function SpeedBar({ route }: { route: Route }) {
  const { locale } = useIntl();
  const bands = route.speed_profile;
  if (bands === undefined || bands.length === 0) {
    return (
      <p className="field__hint">
        <FormattedMessage id="speed.unavailable" />
      </p>
    );
  }
  const segments = barSegments(bands.map((band) => band.share_percent));
  return (
    <div className="speed">
      <h3 className="speed__title">
        <FormattedMessage id="speed.title" />
      </h3>
      <svg
        className="speed__bar"
        viewBox="0 0 100 4"
        preserveAspectRatio="none"
        aria-hidden="true"
        focusable="false"
      >
        {bands.map((band, index) => (
          <rect
            key={band.speed_band}
            className={`speed__seg--${band.speed_band}`}
            x={segments[index]?.x}
            width={segments[index]?.width}
            height="4"
          />
        ))}
      </svg>
      <ul className="speed__legend">
        {bands.map((band) => (
          <li key={band.speed_band}>
            <svg className="speed__key" viewBox="0 0 8 8" aria-hidden="true" focusable="false">
              <rect width="8" height="8" rx="2" className={`speed__seg--${band.speed_band}`} />
            </svg>
            <FormattedMessage id={SPEED_MESSAGES[band.speed_band]} />{' '}
            <Value>{formatApproxPercent(band.share_percent, locale)}</Value>
          </li>
        ))}
      </ul>
      <p className="field__hint">
        <FormattedMessage id="speed.note" />
      </p>
    </div>
  );
}
