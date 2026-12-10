import { Component, lazy, Suspense, useId, type ReactNode } from 'react';
import { FormattedMessage } from 'react-intl';
import type { Route, RoutesData } from '../../api/lookups';
import { FOCUS_LANDING, LookupError, LookupLoading } from '../lookup/LookupStatus';
import type { LookupState } from '../lookup/useLookup';
import { RoadBar, RouteFacts, SpeedBar } from './RouteFacts';

const RouteMap = lazy(() => import('./RouteMap'));

const VARIANT_MESSAGES: Readonly<Record<Route['variant'], string>> = {
  recommended: 'route.variant.recommended',
  alternative: 'route.variant.alternative',
  avoid_motorways_tolls: 'route.variant.avoid_motorways_tolls',
};

/** Keeps a failed map chunk or render error from taking the route information with it. */
class MapBoundary extends Component<{ children: ReactNode }, { failed: boolean }> {
  override state = { failed: false };

  static getDerivedStateFromError() {
    return { failed: true };
  }

  override render() {
    return this.state.failed ? (
      <p className="map map__fallback" role="status">
        <FormattedMessage id="map.unavailable" />
      </p>
    ) : (
      this.props.children
    );
  }
}

export function RouteStep({
  routes,
  selected,
  onSelect,
  onManual,
  manual,
}: {
  routes: LookupState<RoutesData> & { retry: () => void };
  selected: Route | undefined;
  onSelect: (id: string) => void;
  onManual: () => void;
  /** The user is entering the distance themselves: no card is in use. */
  manual: boolean;
}) {
  const name = useId();
  if (routes.status === 'idle') return null;
  const manualButton = (
    <button type="button" className="button button--secondary" onClick={onManual}>
      <FormattedMessage id="journey.manual.instead" />
    </button>
  );
  return (
    <section className="routes card" aria-labelledby="routes-heading">
      <h2 className="card__title" id="routes-heading" tabIndex={-1} {...FOCUS_LANDING}>
        <FormattedMessage id="route.heading" />
      </h2>
      {routes.status === 'loading' ? <LookupLoading id="route.loading" /> : null}
      {routes.status === 'failed' ? (
        <LookupError reason={routes.reason} onRetry={routes.retry}>
          {manualButton}
        </LookupError>
      ) : null}
      {routes.status === 'ok' && selected !== undefined ? (
        <>
          <MapBoundary>
            <Suspense fallback={<div className="map map__canvas skeleton" aria-hidden="true" />}>
              <RouteMap routes={routes.data.routes} selectedId={selected.id} />
            </Suspense>
          </MapBoundary>
          <fieldset className="route-list">
            <legend className="visually-hidden">
              <FormattedMessage id="route.choose" />
            </legend>
            {routes.data.routes.map((route) => (
              <label key={route.id} className="route-card">
                <input
                  type="radio"
                  className="route-card__input"
                  name={name}
                  checked={!manual && route.id === selected.id}
                  onChange={() => {
                    onSelect(route.id);
                  }}
                  // Selecting the already highlighted route leaves manual entry too.
                  onClick={() => {
                    if (manual) onSelect(route.id);
                  }}
                />
                <span className="route-card__body">
                  <span className="route-card__title">
                    <FormattedMessage id={VARIANT_MESSAGES[route.variant]} />
                  </span>
                  <RouteFacts route={route} />
                  <RoadBar route={route} />
                  <SpeedBar route={route} />
                </span>
              </label>
            ))}
          </fieldset>
          {selected.road_breakdown === undefined ? null : (
            <p className="fine-print">
              <FormattedMessage id="road.note" />
            </p>
          )}
          {selected.speed_profile === undefined ? null : (
            <p className="fine-print">
              <FormattedMessage id="speed.note" />
            </p>
          )}
          <p className="attribution">
            <a href={routes.data.attribution.url} target="_blank" rel="noreferrer">
              {routes.data.attribution.text}
            </a>
          </p>
        </>
      ) : null}
    </section>
  );
}
