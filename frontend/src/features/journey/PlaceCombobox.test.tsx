import { act, fireEvent, screen } from '@testing-library/react';
import { useState } from 'react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import type { LookupApi, LookupOutcome, Place, PlacesData } from '../../api/lookups';
import { DESTINATION, ORIGIN, down, fakeLookups, ok } from '../../test/lookups';
import { renderWithIntl } from '../../test/render';
import { PlaceCombobox, SEARCH_DEBOUNCE_MS, type PlaceValue } from './PlaceCombobox';

const found = (places: Place[]) =>
  ok({ places, attribution: { text: 'Synthetic', url: 'https://example.test/' } });

function Harness({ api, picked }: { api: LookupApi; picked: (place: Place | null) => void }) {
  const [value, setValue] = useState<PlaceValue>({ text: '', place: null });
  return (
    <PlaceCombobox
      api={api}
      marker="origin"
      label="From"
      placeholder=""
      value={value}
      onChange={(next) => {
        setValue(next);
        picked(next.place);
      }}
      fallback={<button type="button">Manual</button>}
    />
  );
}

const input = () => screen.getByRole('combobox', { name: 'From' });
const type = (value: string) => {
  fireEvent.focus(input());
  fireEvent.change(input(), { target: { value } });
};
const wait = (ms: number) => act(() => vi.advanceTimersByTimeAsync(ms));
const key = (name: string) => fireEvent.keyDown(input(), { key: name });

describe('PlaceCombobox', () => {
  beforeEach(() => {
    vi.useFakeTimers();
  });
  afterEach(() => {
    vi.useRealTimers();
  });

  it('waits for 3 characters and a pause before searching, once', async () => {
    const places = vi.fn<LookupApi['searchPlaces']>(() => Promise.resolve(found([ORIGIN])));
    renderWithIntl(<Harness api={fakeLookups({ places })} picked={() => undefined} />);
    type('Al');
    await wait(SEARCH_DEBOUNCE_MS);
    expect(places).not.toHaveBeenCalled();
    type('Alp');
    await wait(200);
    type('Alph');
    await wait(SEARCH_DEBOUNCE_MS);
    expect(places).toHaveBeenCalledTimes(1);
    expect(places.mock.calls[0]?.[0]).toBe('Alph');
  });

  it('works from the keyboard: arrows wrap, Enter picks, Escape closes then clears', async () => {
    const places = () => Promise.resolve(found([ORIGIN, DESTINATION]));
    const picked = vi.fn();
    renderWithIntl(<Harness api={fakeLookups({ places })} picked={picked} />);
    type('ville');
    await wait(SEARCH_DEBOUNCE_MS);
    expect(input()).toHaveAttribute('aria-expanded', 'true');
    const options = screen.getAllByRole('option');
    expect(options).toHaveLength(2);
    key('ArrowDown');
    expect(input()).toHaveAttribute('aria-activedescendant', options[0]?.id);
    key('ArrowDown');
    key('ArrowDown');
    expect(input()).toHaveAttribute('aria-activedescendant', options[0]?.id);
    key('ArrowUp');
    expect(input()).toHaveAttribute('aria-activedescendant', options[1]?.id);
    expect(options[1]).toHaveAttribute('aria-selected', 'true');
    key('Escape');
    expect(input()).toHaveAttribute('aria-expanded', 'false');
    expect(input()).toHaveValue('ville');
    key('ArrowDown');
    await wait(SEARCH_DEBOUNCE_MS);
    key('ArrowDown');
    key('Enter');
    expect(input()).toHaveValue('Alphaville');
    expect(input()).toHaveAttribute('aria-expanded', 'false');
    expect(picked).toHaveBeenLastCalledWith(ORIGIN);
    key('Escape');
    expect(input()).toHaveValue('');
  });

  it('aborts a superseded request and never shows its late answer', async () => {
    const calls: {
      signal: AbortSignal;
      resolve: (outcome: LookupOutcome<PlacesData>) => void;
    }[] = [];
    const places: LookupApi['searchPlaces'] = (_query, _language, signal) =>
      new Promise((resolve) => {
        calls.push({ signal, resolve });
      });
    renderWithIntl(<Harness api={fakeLookups({ places })} picked={() => undefined} />);
    type('Alp');
    await wait(SEARCH_DEBOUNCE_MS);
    type('Beta');
    expect(calls[0]?.signal.aborted).toBe(true);
    await wait(SEARCH_DEBOUNCE_MS);
    await act(async () => {
      calls[1]?.resolve(found([DESTINATION]));
      calls[0]?.resolve(found([ORIGIN]));
      await Promise.resolve();
    });
    expect(screen.getByRole('option', { name: /Betaville/ })).toBeInTheDocument();
    expect(screen.queryByRole('option', { name: /Alphaville/ })).toBeNull();
  });

  it('shows empty and error states with a retry and the manual way forward', async () => {
    const places = vi
      .fn<LookupApi['searchPlaces']>()
      .mockResolvedValueOnce(found([]))
      .mockResolvedValueOnce(down())
      .mockResolvedValue(found([ORIGIN]));
    renderWithIntl(<Harness api={fakeLookups({ places })} picked={() => undefined} />);
    type('zzz');
    await wait(SEARCH_DEBOUNCE_MS);
    // Shown, and announced by the always-mounted status region.
    const noMatch = screen.getAllByText(/No matching place/);
    expect(noMatch).toHaveLength(2);
    expect(noMatch.some((element) => element.getAttribute('role') === 'status')).toBe(true);
    expect(screen.getByRole('button', { name: 'Manual' })).toBeInTheDocument();
    type('Alp');
    expect(screen.getByText('Searching…')).toBeInTheDocument();
    await wait(SEARCH_DEBOUNCE_MS);
    expect(screen.getByRole('alert')).toHaveTextContent('not available');
    fireEvent.click(screen.getByRole('button', { name: 'Try again' }));
    await wait(SEARCH_DEBOUNCE_MS);
    expect(screen.getByRole('option', { name: /Alphaville/ })).toBeInTheDocument();
  });

  it('keeps Retry and the fallback reachable by keyboard, and focus is not lost', async () => {
    const places = vi
      .fn<LookupApi['searchPlaces']>()
      .mockResolvedValueOnce(down())
      .mockResolvedValue(found([ORIGIN]));
    renderWithIntl(
      <>
        <Harness api={fakeLookups({ places })} picked={() => undefined} />
        <button type="button">Outside</button>
      </>,
    );
    const focus = (element: HTMLElement) => {
      act(() => {
        element.focus();
      });
    };
    focus(input());
    type('Alp');
    await wait(SEARCH_DEBOUNCE_MS);
    const retry = screen.getByRole('button', { name: 'Try again' });
    focus(retry);
    focus(screen.getByRole('button', { name: 'Manual' }));
    expect(retry).toBeInTheDocument();
    focus(retry);
    fireEvent.click(retry);
    expect(input()).toHaveFocus();
    await wait(SEARCH_DEBOUNCE_MS);
    expect(screen.getByRole('option', { name: /Alphaville/ })).toBeInTheDocument();
    focus(screen.getByRole('button', { name: 'Outside' }));
    expect(screen.queryByRole('option')).toBeNull();
  });
});
