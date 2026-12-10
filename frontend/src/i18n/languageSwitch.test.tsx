import { act, fireEvent, render, screen, within } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { App } from '../App';
import { fakeApi } from '../test/fixtures';
import { fakeLookups } from '../test/lookups';
import ar from './messages/ar.json';
import fr from './messages/fr.json';
import { LocaleRoot } from './LocaleRoot';

function renderApp(initial: string, onChange?: (locale: string) => void) {
  const consoleError = vi.spyOn(console, 'error');
  render(
    <LocaleRoot initial={initial} onChange={onChange}>
      <App
        createApi={() => Promise.resolve(fakeApi({}))}
        createLookups={() => Promise.resolve(fakeLookups())}
      />
    </LocaleRoot>,
  );
  return consoleError;
}

afterEach(() => {
  document.documentElement.lang = '';
  document.documentElement.dir = '';
});

describe('language switching', () => {
  it('switches en -> ar -> fr, sets lang and dir, and keeps what the user typed', async () => {
    const onChange = vi.fn();
    const consoleError = renderApp('en', onChange);
    expect(document.documentElement.lang).toBe('en');
    expect(document.documentElement.dir).toBe('ltr');
    const from = screen.getByRole('combobox', { name: 'From' });
    fireEvent.change(from, { target: { value: 'Ariana' } });

    const switcher = screen.getByRole('combobox', { name: 'Language' });
    expect(
      within(switcher)
        .getAllByRole('option')
        .map((o) => o.textContent),
    ).toEqual(['English', 'Français', 'العربية']);
    act(() => {
      fireEvent.change(switcher, { target: { value: 'ar' } });
    });
    expect(onChange).toHaveBeenCalledWith('ar');
    expect(document.documentElement.lang).toBe('ar');
    expect(document.documentElement.dir).toBe('rtl');
    expect(document.title).toBe(ar['app.title']);
    expect(await screen.findByRole('heading', { level: 1 })).toHaveTextContent(ar['app.tagline']);
    expect(screen.getByRole('combobox', { name: ar['journey.from'] })).toHaveValue('Ariana');

    act(() => {
      fireEvent.change(screen.getByRole('combobox', { name: ar['language.label'] }), {
        target: { value: 'fr' },
      });
    });
    expect(document.documentElement.dir).toBe('ltr');
    expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent(fr['app.tagline']);
    expect(screen.getByRole('combobox', { name: fr['journey.from'] })).toHaveValue('Ariana');
    expect(consoleError).not.toHaveBeenCalled();
  });

  it('starts right to left for Arabic', () => {
    renderApp('ar');
    expect(document.documentElement.dir).toBe('rtl');
    expect(screen.getByRole('banner')).toHaveTextContent(ar['app.title']);
  });
});
