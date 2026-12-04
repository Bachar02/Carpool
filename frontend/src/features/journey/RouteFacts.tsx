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

const ROAD_MESSAGES = {
  motorway: 'road.motorway',
  major: 'road.major',
  local: 'road.local',
  other: 'road.other',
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
      <span className="route-facts__note">
        <FormattedMessage id="route.noTraffic" />
      </span>
      <span className="route-facts__flags">
        {route.has_toll === true ? (
          <span className="chip">
            <FormattedMessage id="route.toll" />
          </span>
        ) : null}
        {route.has_ferry === true ? (
          <span className="chip">
            <FormattedMessage id="route.ferry" />
          </span>
        ) : null}
        {route.elevation === undefined ? null : (
          <span className="chip">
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

/** Stacked road-type bar (SVG attributes, no inline styles) with a text legend. */
export function RoadBar({ route }: { route: Route }) {
  const { locale } = useIntl();
  const slices = route.road_breakdown;
  if (slices === undefined || slices.length === 0) return null;
  const segments = barSegments(slices.map((slice) => slice.share_percent));
  return (
    <span className="road">
      <svg
        className="road__bar"
        viewBox="0 0 100 4"
        preserveAspectRatio="none"
        aria-hidden="true"
        focusable="false"
      >
        {slices.map((slice, index) => (
          <rect
            key={slice.category}
            className={`road__seg road__seg--${slice.category}`}
            x={segments[index]?.x}
            width={segments[index]?.width}
            height="4"
          />
        ))}
      </svg>
      <span className="road__legend">
        {slices.map((slice) => (
          <span key={slice.category} className="road__key">
            <svg className="road__dot" viewBox="0 0 8 8" aria-hidden="true" focusable="false">
              <circle cx="4" cy="4" r="4" className={`road__seg--${slice.category}`} />
            </svg>
            <FormattedMessage id={ROAD_MESSAGES[slice.category]} />{' '}
            <Value>{formatApproxPercent(slice.share_percent, locale)}</Value>
          </span>
        ))}
      </span>
    </span>
  );
}
