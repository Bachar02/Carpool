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

/** Stacked share bar (SVG attributes, no inline styles) with a text legend. */
function ShareBar({
  items,
}: {
  items: readonly { key: string; tone: string; message: string; share: string }[];
}) {
  const { locale } = useIntl();
  const segments = barSegments(items.map((item) => item.share));
  return (
    <span className="road">
      <svg
        className="road__bar"
        viewBox="0 0 100 4"
        preserveAspectRatio="none"
        aria-hidden="true"
        focusable="false"
      >
        {items.map((item, index) => (
          <rect
            key={item.key}
            className={item.tone}
            x={segments[index]?.x}
            width={segments[index]?.width}
            height="4"
          />
        ))}
      </svg>
      <span className="road__legend">
        {items.map((item) => (
          <span key={item.key} className="road__key">
            <svg className="road__dot" viewBox="0 0 8 8" aria-hidden="true" focusable="false">
              <circle cx="4" cy="4" r="4" className={item.tone} />
            </svg>
            <FormattedMessage id={item.message} />{' '}
            <Value>{formatApproxPercent(item.share, locale)}</Value>
          </span>
        ))}
      </span>
    </span>
  );
}

/**
 * Road-type mix of the route. When the provider gave neither a road mix nor speeds (a failed or
 * timed-out enrichment call), says so instead of showing nothing.
 */
export function RoadBar({ route }: { route: Route }) {
  const slices = route.road_breakdown;
  if (slices === undefined || slices.length === 0) {
    const speeds = route.speed_profile;
    return speeds === undefined || speeds.length === 0 ? (
      <span className="route-facts__note">
        <FormattedMessage id="route.mixUnavailable" />
      </span>
    ) : null;
  }
  return (
    <ShareBar
      items={slices.map((slice) => ({
        key: slice.category,
        tone: `road__seg--${slice.category}`,
        message: ROAD_MESSAGES[slice.category],
        share: slice.share_percent,
      }))}
    />
  );
}

/** Modelled speed bands (the router's road speeds, not traffic). */
export function SpeedBar({ route }: { route: Route }) {
  const bands = route.speed_profile;
  if (bands === undefined || bands.length === 0) return null;
  return (
    <span className="speed">
      <span className="speed__title">
        <FormattedMessage id="speed.title" />
      </span>
      <ShareBar
        items={bands.map((band) => ({
          key: band.speed_band,
          tone: `speed__seg--${band.speed_band}`,
          message: SPEED_MESSAGES[band.speed_band],
          share: band.share_percent,
        }))}
      />
    </span>
  );
}
