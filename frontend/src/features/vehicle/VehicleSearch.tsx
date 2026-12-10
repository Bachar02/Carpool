import { useEffect, useId, useRef, useState, type KeyboardEvent } from 'react';
import { FormattedMessage, useIntl } from 'react-intl';
import type { LookupApi, VehicleSearchData } from '../../api/lookups';
import { scrollIntoViewIfSupported } from '../../ui/dom';
import { LookupError, LookupLoading } from '../lookup/LookupStatus';
import { useLookup } from '../lookup/useLookup';

export const VEHICLE_SEARCH_DEBOUNCE_MS = 300;
const MIN_LENGTH = 2;
const MAX_LENGTH = 60;

type Match = VehicleSearchData['matches'][number];

const nameOf = (match: Match) => `${match.make} ${match.model}`;

/**
 * Make/model search (same WAI-ARIA combobox pattern as PlaceCombobox). It never chooses a version.
 * The browse selects and manual entry stay available.
 */
export function VehicleSearch({
  api,
  market,
  picked,
  onPick,
}: {
  api: LookupApi;
  /** Empty until chosen: the search is per market. */
  market: string;
  picked: { make: string; model: string };
  onPick: (match: Match) => void;
}) {
  const id = useId();
  const intl = useIntl();
  const inputRef = useRef<HTMLInputElement>(null);
  const [typed, setTyped] = useState({ text: '', chosen: false });
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState<number | null>(null);
  // A picked name disappears once the selects show another vehicle.
  const text = typed.chosen && typed.text !== nameOf(picked) ? '' : typed.text;
  const query = text.trim();
  const searchable = market !== '' && open && !typed.chosen && query.length >= MIN_LENGTH;
  const search = useLookup(
    searchable ? JSON.stringify([market, query]) : null,
    (signal) => api.searchVehicles(market, query, signal),
    VEHICLE_SEARCH_DEBOUNCE_MS,
  );

  const matches = search.status === 'ok' ? search.data.matches : [];
  const expanded = matches.length > 0;
  const indices = matches.map((_match, index) => index);
  const activeIndex = active !== null && indices.includes(active) ? active : null;
  const optionId = (index: number) => `${id}-option-${String(index)}`;
  const label = intl.formatMessage({ id: 'vehicle.search.label' });

  // The list scrolls: keep the keyboard-highlighted match in view.
  const activeId = activeIndex === null ? undefined : optionId(activeIndex);
  useEffect(() => {
    const option = activeId === undefined ? null : document.getElementById(activeId);
    if (option !== null) scrollIntoViewIfSupported(option, { block: 'nearest' });
  }, [activeId]);

  const pick = (match: Match) => {
    setTyped({ text: nameOf(match), chosen: true });
    setOpen(false);
    setActive(null);
    onPick(match);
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
      // Never submits the evaluation form around it.
      event.preventDefault();
      const match = activeIndex === null ? undefined : matches[activeIndex];
      if (match !== undefined) pick(match);
    } else if (event.key === 'Escape') {
      event.preventDefault();
      if (open && search.status !== 'idle') setOpen(false);
      else setTyped({ text: '', chosen: false });
      setActive(null);
    }
  };

  return (
    <div
      className="vehicle-search"
      onBlur={(event) => {
        if (!event.currentTarget.contains(event.relatedTarget)) setOpen(false);
      }}
    >
      <label className="field__label" htmlFor={id}>
        {label}
      </label>
      <input
        ref={inputRef}
        id={id}
        className="vehicle-search__input"
        type="text"
        role="combobox"
        aria-autocomplete="list"
        aria-expanded={expanded}
        aria-controls={`${id}-list`}
        aria-activedescendant={activeId}
        autoComplete="off"
        spellCheck={false}
        maxLength={MAX_LENGTH}
        placeholder={intl.formatMessage({
          id: market === '' ? 'vehicle.search.needsMarket' : 'vehicle.search.placeholder',
        })}
        disabled={market === ''}
        value={text}
        onChange={(event) => {
          setOpen(true);
          setActive(null);
          setTyped({ text: event.target.value, chosen: false });
        }}
        onKeyDown={onKeyDown}
      />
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
          {matches.map((match, index) => (
            <li
              key={JSON.stringify([match.make, match.model])}
              id={optionId(index)}
              role="option"
              aria-selected={index === activeIndex}
              className="place__option"
              onClick={() => {
                pick(match);
              }}
            >
              <bdi className="place__option-label">{nameOf(match)}</bdi>
            </li>
          ))}
        </ul>
        {search.status === 'loading' ? <LookupLoading id="vehicle.search.loading" /> : null}
        {search.status === 'ok' && !expanded ? (
          // Announced by the always-mounted status region below (a live region created together
          // with its text may not be read out).
          <p className="place__empty">
            <FormattedMessage id="vehicle.search.none" />
          </p>
        ) : null}
        {search.status === 'failed' ? (
          <LookupError
            reason={search.reason}
            onRetry={() => {
              // The button is about to disappear: keep focus in the field.
              inputRef.current?.focus();
              search.retry();
            }}
          />
        ) : null}
      </div>
      <p className="visually-hidden" role="status">
        {expanded ? (
          <FormattedMessage id="vehicle.search.found" values={{ count: matches.length }} />
        ) : search.status === 'ok' ? (
          <FormattedMessage id="vehicle.search.none" />
        ) : null}
      </p>
    </div>
  );
}
