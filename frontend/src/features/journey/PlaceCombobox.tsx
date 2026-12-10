import { useId, useRef, useState, type KeyboardEvent, type ReactNode } from 'react';
import { FormattedMessage, useIntl } from 'react-intl';
import type { Coordinate, LookupApi, Place, PlaceLanguage } from '../../api/lookups';
import { LookupError, LookupLoading } from '../lookup/LookupStatus';
import { useLookup } from '../lookup/useLookup';

export const SEARCH_DEBOUNCE_MS = 400;
const SEARCH_MIN_LENGTH = 3;
const SEARCH_MAX_LENGTH = 120;

export interface PlaceValue {
  text: string;
  place: Place | null;
}

function placeLanguage(locale: string): PlaceLanguage {
  const base = locale.split('-')[0];
  return base === 'en' || base === 'fr' || base === 'de' ? base : 'default';
}

/**
 * Editable combobox with a listbox popup (WAI-ARIA 1.2 pattern): focus stays in the input, arrows
 * move the active option, Enter picks it, Escape closes the list and then clears the field.
 */
export function PlaceCombobox({
  api,
  label,
  placeholder,
  marker,
  value,
  onChange,
  fallback,
  near,
}: {
  api: LookupApi | null;
  label: string;
  placeholder: string;
  marker: 'origin' | 'destination';
  value: PlaceValue;
  onChange: (value: PlaceValue) => void;
  /** The manual way forward, offered when the search fails or finds nothing. */
  fallback: ReactNode;
  /** Location bias: the other end of the journey once chosen (never the device's location). */
  near?: Coordinate | undefined;
}) {
  const id = useId();
  const intl = useIntl();
  const inputRef = useRef<HTMLInputElement>(null);
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState<number | null>(null);
  const query = value.text.trim();
  const searchable =
    api !== null && open && value.place === null && query.length >= SEARCH_MIN_LENGTH;
  const search = useLookup(
    searchable ? query : null,
    (signal) =>
      api === null
        ? Promise.resolve({ kind: 'aborted' } as const)
        : api.searchPlaces(query, placeLanguage(intl.locale), signal, near),
    SEARCH_DEBOUNCE_MS,
  );

  const places = search.status === 'ok' ? search.data.places : [];
  const expanded = places.length > 0;
  const indices = places.map((_place, index) => index);
  const activeIndex = active !== null && indices.includes(active) ? active : null;
  const optionId = (index: number) => `${id}-option-${String(index)}`;

  const pick = (place: Place) => {
    setOpen(false);
    setActive(null);
    onChange({ text: place.label, place });
  };

  const onKeyDown = (event: KeyboardEvent<HTMLInputElement>) => {
    if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
      event.preventDefault();
      setOpen(true);
      if (!expanded) return;
      const down = event.key === 'ArrowDown';
      const next =
        activeIndex === null
          ? undefined
          : indices.find((i) => (down ? i === activeIndex + 1 : i + 1 === activeIndex));
      setActive(next ?? (down ? indices[0] : indices.at(-1)) ?? null);
    } else if (event.key === 'Enter') {
      event.preventDefault();
      const place = activeIndex === null ? undefined : places[activeIndex];
      if (place !== undefined) pick(place);
    } else if (event.key === 'Escape') {
      event.preventDefault();
      if (open && search.status !== 'idle') setOpen(false);
      else onChange({ text: '', place: null });
      setActive(null);
    }
  };

  return (
    // The popup holds buttons and a link: close only when focus leaves the whole widget.
    <div
      className="place"
      onBlur={(event) => {
        if (!event.currentTarget.contains(event.relatedTarget)) setOpen(false);
      }}
    >
      <label className="place__label" htmlFor={id}>
        {label}
      </label>
      <div className="place__control">
        <span className={`place__marker place__marker--${marker}`} aria-hidden="true" />
        <input
          ref={inputRef}
          id={id}
          className="place__input"
          type="text"
          role="combobox"
          aria-autocomplete="list"
          aria-expanded={expanded}
          aria-controls={`${id}-list`}
          aria-activedescendant={activeIndex === null ? undefined : optionId(activeIndex)}
          autoComplete="off"
          spellCheck={false}
          maxLength={SEARCH_MAX_LENGTH}
          placeholder={placeholder}
          value={value.text}
          onChange={(event) => {
            setOpen(true);
            setActive(null);
            onChange({ text: event.target.value, place: null });
          }}
          onKeyDown={onKeyDown}
        />
      </div>
      {/* Pressing inside the popup must not blur the input first, or it would vanish. */}
      <div
        className="place__popup"
        onMouseDown={(event) => {
          event.preventDefault();
        }}
        onKeyDown={(event) => {
          if (event.key !== 'Escape') return;
          event.preventDefault();
          inputRef.current?.focus();
          setOpen(false);
          setActive(null);
        }}
      >
        <ul
          className="place__list"
          id={`${id}-list`}
          role="listbox"
          aria-label={label}
          hidden={!expanded}
        >
          {places.map((place, index) => (
            <li
              key={`${place.location.lat},${place.location.lon},${place.label}`}
              id={optionId(index)}
              role="option"
              aria-selected={index === activeIndex}
              className="place__option"
              onClick={() => {
                pick(place);
              }}
            >
              <span className="place__option-label">
                <bdi>{place.label}</bdi>
              </span>
              {place.context === undefined ? null : (
                <span className="place__option-context">
                  <bdi>{place.context}</bdi>
                </span>
              )}
            </li>
          ))}
        </ul>
        {search.status === 'ok' && expanded ? (
          <p className="attribution">
            <a href={search.data.attribution.url} target="_blank" rel="noreferrer">
              {search.data.attribution.text}
            </a>
          </p>
        ) : null}
        {search.status === 'loading' ? <LookupLoading id="place.searching" /> : null}
        {search.status === 'ok' && !expanded ? (
          // Announced by the always-mounted status region below (a live region created together
          // with its text may not be read out).
          <div className="place__empty">
            <p>
              <FormattedMessage id="place.none" />
            </p>
            {fallback}
          </div>
        ) : null}
        {search.status === 'failed' ? (
          <LookupError
            reason={search.reason}
            onRetry={() => {
              // The button is about to disappear: keep focus in the field.
              inputRef.current?.focus();
              search.retry();
            }}
          >
            {fallback}
          </LookupError>
        ) : null}
      </div>
      <p className="visually-hidden" role="status">
        {expanded ? (
          <FormattedMessage id="place.found" values={{ count: places.length }} />
        ) : search.status === 'ok' ? (
          <FormattedMessage id="place.none" />
        ) : null}
      </p>
    </div>
  );
}
