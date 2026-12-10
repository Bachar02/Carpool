import { FormattedMessage, useIntl } from 'react-intl';
import type { LookupApi } from '../../api/lookups';
import { PlaceCombobox, type PlaceValue } from './PlaceCombobox';

export const NO_PLACE: PlaceValue = { text: '', place: null };

export interface Journey {
  origin: PlaceValue;
  destination: PlaceValue;
}

/** From / To search with the privacy note and the (secondary) manual way in. */
export function JourneySearch({
  api,
  journey,
  onChange,
  onManual,
}: {
  api: LookupApi | null;
  journey: Journey;
  onChange: (journey: Journey) => void;
  onManual: () => void;
}) {
  const intl = useIntl();
  const fallback = (
    <button type="button" className="link-button" onClick={onManual}>
      <FormattedMessage id="journey.manual.instead" />
    </button>
  );
  return (
    <div className="search">
      <div className="search__fields">
        <PlaceCombobox
          api={api}
          marker="origin"
          label={intl.formatMessage({ id: 'journey.from' })}
          placeholder={intl.formatMessage({ id: 'journey.from.placeholder' })}
          value={journey.origin}
          onChange={(origin) => {
            onChange({ ...journey, origin });
          }}
          fallback={fallback}
          near={journey.destination.place?.location}
        />
        <button
          type="button"
          className="search__swap"
          aria-label={intl.formatMessage({ id: 'journey.swap' })}
          onClick={() => {
            onChange({ origin: journey.destination, destination: journey.origin });
          }}
        >
          <svg viewBox="0 0 24 24" aria-hidden="true" focusable="false">
            <path d="M8 4v15M8 4 4 8M8 4l4 4M16 20V5M16 20l-4-4M16 20l4-4" />
          </svg>
        </button>
        <PlaceCombobox
          api={api}
          marker="destination"
          label={intl.formatMessage({ id: 'journey.to' })}
          placeholder={intl.formatMessage({ id: 'journey.to.placeholder' })}
          value={journey.destination}
          onChange={(destination) => {
            onChange({ ...journey, destination });
          }}
          fallback={fallback}
          near={journey.origin.place?.location}
        />
      </div>
      <p className="search__privacy">
        <FormattedMessage id="privacy.search" />
      </p>
      <p className="search__manual">
        <FormattedMessage id="journey.cantFind" /> {fallback}
      </p>
    </div>
  );
}
