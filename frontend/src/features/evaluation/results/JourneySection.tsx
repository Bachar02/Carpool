import { FormattedMessage } from 'react-intl';
import type { Powertrain, PriceReference, Route } from '../../../api/lookups';
import { RoadBar, RouteFacts, SpeedBar } from '../../journey/RouteFacts';

/** What the user selected when the estimate was requested. Display only. */
export interface TripContext {
  /** Present only when the distance sent was this route's, untouched. */
  route?: Route | undefined;
  origin?: string | undefined;
  destination?: string | undefined;
  vehicle?: string | undefined;
  /** The consumption sent was the user's, not the selected vehicle's. */
  ownFigures?: boolean | undefined;
  powertrain?: Powertrain | undefined;
  priceReference?: PriceReference | undefined;
}

export function JourneySection({ context }: { context: TripContext }) {
  const { route, origin, destination, vehicle, ownFigures } = context;
  if (route === undefined && vehicle === undefined) return null;
  return (
    <section className="section" aria-labelledby="journey-result-heading">
      <h3 className="section__title" id="journey-result-heading">
        <FormattedMessage id="journey.result.heading" />
      </h3>
      {route === undefined ? null : (
        <>
          <p className="journey-line">
            <FormattedMessage
              id="journey.fromTo"
              values={{ origin: <bdi>{origin}</bdi>, destination: <bdi>{destination}</bdi> }}
            />
          </p>
          <RouteFacts route={route} />
          <RoadBar route={route} />
          <SpeedBar route={route} />
          {route.road_breakdown === undefined ? null : (
            <p className="section__note">
              <FormattedMessage id="road.note" />
            </p>
          )}
          {route.speed_profile === undefined ? null : (
            <p className="section__note">
              <FormattedMessage id="speed.note" />
            </p>
          )}
        </>
      )}
      {vehicle === undefined ? null : (
        <p className="section__lead">
          <FormattedMessage
            id="journey.result.vehicle"
            values={{ vehicle: <bdi>{vehicle}</bdi> }}
          />
        </p>
      )}
      {vehicle !== undefined && ownFigures === true ? (
        <p className="section__note">
          <FormattedMessage id="journey.result.ownFigures" />
        </p>
      ) : null}
    </section>
  );
}
