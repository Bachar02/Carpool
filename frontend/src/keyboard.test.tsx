// Keyboard-only operation and focus management (WCAG 2.1.1, 2.1.2, 2.4.3, 3.3.1), in each locale.
// jsdom has no layout and does not implement Tab or the native arrow-key behaviour of radio groups,
// so the sequential order is derived from the DOM (as browsers do without positive tabindex) and
// the visual order, focus visibility and native keys are checked in real browsers
// (docs/reviews/M4a-accessibility-audit.md).
import { fireEvent, screen, waitFor } from '@testing-library/react';
import { afterEach, describe, expect, it } from 'vitest';
import type { LookupApi } from './api/lookups';
import { fieldDomId } from './features/evaluation/form/fields';
import {
  LOCALES,
  WAIT,
  byId,
  finishAndSubmit,
  messageIn,
  mountApp,
  pickJourney,
  pickPlace,
  pickVehicle,
  resetDocument,
  richLookups,
  type Locale,
} from './test/journey';
import { down, ok } from './test/lookups';

afterEach(resetDocument);

const FOCUSABLE = 'a[href], button, input, select, textarea, summary, [tabindex]';

function hiddenInDom(element: Element): boolean {
  return (
    element.closest('[hidden], [inert], [aria-hidden="true"]') !== null ||
    element.closest('details:not([open])') !== null
  );
}

/**
 * The Tab sequence as a browser derives it from the DOM: focusable, enabled, not hidden, tabindex
 * not negative, one stop per radio group (the checked radio, else the first).
 */
function tabSequence(): HTMLElement[] {
  const seenGroups = new Set<string>();
  const stops: HTMLElement[] = [];
  for (const element of document.querySelectorAll<HTMLElement>(FOCUSABLE)) {
    if (element.tabIndex < 0 || element.matches(':disabled') || hiddenInDom(element)) continue;
    if (element instanceof HTMLInputElement && element.type === 'radio') {
      if (seenGroups.has(element.name)) continue;
      seenGroups.add(element.name);
      const group = [
        ...document.querySelectorAll<HTMLInputElement>(`input[type=radio][name="${element.name}"]`),
      ];
      stops.push(group.find((radio) => radio.checked) ?? element);
      continue;
    }
    if (element.closest('details:not([open])') !== null && element.tagName !== 'SUMMARY') continue;
    stops.push(element);
  }
  return stops;
}

const positionOf = (stops: HTMLElement[], element: Element | null) =>
  element === null ? -1 : stops.indexOf(element as HTMLElement);

/** Focuses the control, then activates it (as Enter or Space on a focused button does). */
function press(element: HTMLElement) {
  element.focus();
  fireEvent.click(element);
}

describe.each(LOCALES)('keyboard and focus, %s', (locale: Locale) => {
  const t = messageIn(locale);

  it('has no positive tabindex and a Tab order that follows the journey', async () => {
    mountApp(locale);
    await pickJourney(locale);
    await pickVehicle(locale);
    await finishAndSubmit(locale);
    expect(document.querySelectorAll('[tabindex]:not([tabindex="0"]):not([tabindex="-1"])')).toHaveLength(0);
    const stops = tabSequence();
    const order = [
      screen.getByRole('combobox', { name: t('language.label') }),
      screen.getByRole('combobox', { name: t('journey.from') }),
      screen.getByRole('button', { name: t('journey.swap') }),
      screen.getByRole('combobox', { name: t('journey.to') }),
      screen.getByRole('radio', { name: new RegExp(t('route.variant.recommended')) }),
      screen.getByRole('combobox', { name: t('vehicle.market') }),
      screen.getByRole('combobox', { name: t('vehicle.search.label') }),
      screen.getByRole('combobox', { name: t('vehicle.variant') }),
      byId(fieldDomId('priceAmount')),
      byId(`${fieldDomId('occupantCount')}-3`),
      byId(fieldDomId('advertisedAmount')),
      screen.getByRole('button', { name: t('form.submit.update') }),
    ].map((element) => positionOf(stops, element));
    expect(order).not.toContain(-1);
    expect([...order].sort((a, b) => (a < b ? -1 : 1))).toEqual(order);
  });

  it('picks both places with arrows and Enter, and Escape closes then clears', async () => {
    mountApp(locale);
    const from = await screen.findByRole('combobox', { name: t('journey.from') });
    from.focus();
    fireEvent.change(from, { target: { value: 'Alpha' } });
    await screen.findByRole('option', { name: /Alphaville/ }, WAIT);
    expect(from).toHaveAttribute('aria-expanded', 'true');
    fireEvent.keyDown(from, { key: 'ArrowUp' });
    const option = screen.getByRole('option', { name: /Alphaville/ });
    expect(from).toHaveAttribute('aria-activedescendant', option.id);
    expect(option).toHaveAttribute('aria-selected', 'true');
    // Tab is never captured by the combobox (no keyboard trap).
    expect(fireEvent.keyDown(from, { key: 'Tab' })).toBe(true);
    fireEvent.keyDown(from, { key: 'Escape' });
    expect(from).toHaveValue('Alpha');
    expect(screen.queryByRole('listbox')).toBeNull();
    fireEvent.keyDown(from, { key: 'Escape' });
    expect(from).toHaveValue('');
    fireEvent.change(from, { target: { value: 'Alpha' } });
    await screen.findByRole('option', { name: /Alphaville/ }, WAIT);
    fireEvent.keyDown(from, { key: 'ArrowDown' });
    fireEvent.keyDown(from, { key: 'Enter' });
    expect(from).toHaveValue('Alphaville');
    expect(from).toHaveFocus();
    const to = screen.getByRole('combobox', { name: t('journey.to') });
    to.focus();
    fireEvent.change(to, { target: { value: 'Beta' } });
    await screen.findByRole('option', { name: /Betaville/ }, WAIT);
    fireEvent.keyDown(to, { key: 'ArrowDown' });
    fireEvent.keyDown(to, { key: 'Enter' });
    await screen.findByRole('radio', { name: new RegExp(t('route.variant.recommended')) }, WAIT);
    expect(to).toHaveFocus();
  });

  it('picks make and model with the keyboard and Escape leaves the search', async () => {
    mountApp(
      locale,
      richLookups({
        search: () => Promise.resolve(ok({ matches: [{ make: 'Maker', model: 'Model T' }] })),
      }),
    );
    await pickJourney(locale);
    fireEvent.change(screen.getByRole('combobox', { name: t('vehicle.market') }), {
      target: { value: 'fr' },
    });
    const search = screen.getByRole('combobox', { name: t('vehicle.search.label') });
    search.focus();
    fireEvent.change(search, { target: { value: 'Mod' } });
    await screen.findByRole('option', { name: 'Maker Model T' }, WAIT);
    fireEvent.keyDown(search, { key: 'Escape' });
    expect(screen.queryByRole('listbox')).toBeNull();
    fireEvent.keyDown(search, { key: 'ArrowDown' });
    await screen.findByRole('option', { name: 'Maker Model T' }, WAIT);
    fireEvent.keyDown(search, { key: 'ArrowDown' });
    fireEvent.keyDown(search, { key: 'Enter' });
    expect(search).toHaveValue('Maker Model T');
    expect(search).toHaveFocus();
  });

  it('moves focus to the new content after each action that replaces the control', async () => {
    mountApp(locale);
    await pickJourney(locale);
    await pickVehicle(locale);
    press(await screen.findByRole('button', { name: t('price.use') }, WAIT));
    expect(byId(fieldDomId('priceAmount'))).toHaveFocus();
    press(screen.getByRole('button', { name: t('vehicle.override') }));
    expect(byId(fieldDomId('consumptionValue'))).toHaveFocus();
    fireEvent.change(byId(fieldDomId('consumptionValue')), { target: { value: '6' } });
    press(screen.getByRole('button', { name: t('vehicle.restore') }));
    expect(document.activeElement).not.toBe(document.body);
    press(screen.getByRole('button', { name: new RegExp(t('form.expenses.summary')) }));
    press(screen.getByRole('button', { name: t('form.expenses.add') }));
    expect(byId(fieldDomId('expense.0.kind'))).toHaveFocus();
    press(screen.getByRole('button', { name: t('form.expenses.removeLabel', { number: '1' }) }));
    expect(screen.getByRole('button', { name: t('form.expenses.add') })).toHaveFocus();
    press(screen.getByRole('button', { name: t('vehicle.manual.enter') }));
    expect(byId(fieldDomId('consumptionValue'))).toHaveFocus();
    press(screen.getByRole('button', { name: t('vehicle.search.instead') }));
    expect(document.activeElement).not.toBe(document.body);
    await waitFor(() => {
      expect(screen.getByRole('combobox', { name: t('vehicle.market') })).toBeEnabled();
    });
  });

  it('keeps focus in the page when a retry removes its button', async () => {
    const routes = (() => {
      let calls = 0;
      const fn: LookupApi['findRoutes'] = () => {
        calls = calls === 0 ? 1 : 2;
        return calls === 1 ? Promise.resolve(down()) : new Promise(() => undefined);
      };
      return fn;
    })();
    mountApp(
      locale,
      richLookups({ routes, search: () => Promise.resolve(down()) }),
    );
    await pickPlace(locale, 'journey.from', 'Alpha');
    await pickPlace(locale, 'journey.to', 'Beta');
    const routeRetry = await screen.findByRole('button', { name: t('lookup.retry') }, WAIT);
    press(routeRetry);
    expect(screen.getByRole('heading', { name: t('route.heading') })).toHaveFocus();
    fireEvent.change(await screen.findByRole('combobox', { name: t('vehicle.market') }, WAIT), {
      target: { value: 'fr' },
    });
    const search = screen.getByRole('combobox', { name: t('vehicle.search.label') });
    search.focus();
    fireEvent.change(search, { target: { value: 'Mod' } });
    press(await screen.findByRole('button', { name: t('lookup.retry') }, WAIT));
    expect(search).toHaveFocus();
  });

  it('focuses the errors, each field from the summary, then the results', async () => {
    mountApp(locale);
    await screen.findByRole('combobox', { name: t('journey.from') });
    press(screen.getAllByRole('button', { name: t('journey.manual.instead') })[0] as HTMLElement);
    const distance = await screen.findByRole('textbox', { name: t('form.distance.label') });
    expect(distance).toHaveFocus();
    press(screen.getByRole('button', { name: t('form.submit') }));
    const summary = document.querySelector<HTMLElement>('.error-summary');
    expect(summary).toHaveFocus();
    const links = summary?.querySelectorAll('a') ?? [];
    expect(links.length).toBeGreaterThan(0);
    for (const link of links) {
      fireEvent.click(link);
      const target = byId(link.getAttribute('href')?.slice(1) ?? '');
      expect(target).toHaveFocus();
      expect(target.closest('[aria-invalid="true"]')).not.toBeNull();
    }
    fireEvent.change(distance, { target: { value: '350' } });
    fireEvent.change(byId(fieldDomId('consumptionValue')), { target: { value: '6.5' } });
    fireEvent.change(byId(fieldDomId('priceAmount')), { target: { value: '1.80' } });
    fireEvent.change(byId(fieldDomId('priceCurrency')), { target: { value: 'EUR' } });
    fireEvent.click(byId(fieldDomId('consumptionBasis')));
    fireEvent.click(byId(`${fieldDomId('occupantCount')}-3`));
    press(screen.getByRole('button', { name: t('form.submit') }));
    const heading = await screen.findByRole('heading', { name: t('results.heading') }, WAIT);
    await waitFor(() => {
      expect(heading).toHaveFocus();
    });
  });

  it('keeps focus on the submit button when a failed submission is retried', async () => {
    mountApp(locale, richLookups(), [
      { kind: 'network_error', reason: 'network' },
      { kind: 'network_error', reason: 'timeout' },
    ]);
    await pickJourney(locale);
    await pickVehicle(locale);
    fireEvent.click(await screen.findByRole('button', { name: t('price.use') }, WAIT));
    fireEvent.click(byId(`${fieldDomId('occupantCount')}-3`));
    const submit = screen.getByRole('button', { name: t('form.submit') });
    press(submit);
    const alert = await screen.findByRole('alert', {}, WAIT);
    press(alert.querySelector('button') as HTMLButtonElement);
    expect(submit).toHaveFocus();
    await screen.findByRole('alert', {}, WAIT);
    expect(submit).toHaveFocus();
  });
});
