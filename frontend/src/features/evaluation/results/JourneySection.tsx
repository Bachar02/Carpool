import { FormattedMessage } from 'react-intl';
import type { Powertrain, PriceReference, Route } from '../../../api/lookups';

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

/** Whose estimate this is: the places and the car, as they were when it was requested. */
export function JourneySection({ context }: { context: TripContext }) {
  const { route, origin, destination, vehicle, ownFigures } = context;
  if (route === undefined && vehicle === undefined) return null;
  return (
    <div className="journey-line">
      {route === undefined ? null : (
        <p className="journey-line__places">
          <FormattedMessage
            id="journey.fromTo"
            values={{ origin: <bdi>{origin}</bdi>, destination: <bdi>{destination}</bdi> }}
          />
        </p>
      )}
      {vehicle === undefined ? null : (
        <p>
          <bdi>{vehicle}</bdi>
        </p>
      )}
      {vehicle !== undefined && ownFigures === true ? (
        <p>
          <FormattedMessage id="journey.result.ownFigures" />
        </p>
      ) : null}
    </div>
  );
}
