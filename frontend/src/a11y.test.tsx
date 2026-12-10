// Automated accessibility checks (axe-core, WCAG 2.1 A/AA + best practices) of every state of the
// journey, in each catalogue locale. Colour contrast and other layout rules cannot run in jsdom
// (see src/test/axe.ts); they are checked in a real browser (docs/reviews/M4a-accessibility-audit.md).
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { afterEach, describe, expect, it } from 'vitest';
import { fieldDomId } from './features/evaluation/form/fields';
import { axeFindings } from './test/axe';
import { fakeApi } from './test/fixtures';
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
} from './test/journey';
import { down, ok } from './test/lookups';
import { App } from './App';
import { LocaleRoot } from './i18n/LocaleRoot';

afterEach(resetDocument);

async function expectNoViolations() {
  expect(await axeFindings()).toEqual([]);
}

describe.each(LOCALES)('axe, %s', (locale) => {
  const t = messageIn(locale);

  it('landing', async () => {
    mountApp(locale);
    await screen.findByRole('combobox', { name: t('journey.from') });
    expect(document.documentElement).toHaveAttribute('lang', locale);
    expect(document.documentElement).toHaveAttribute('dir', locale === 'ar' ? 'rtl' : 'ltr');
    await expectNoViolations();
  });

  it('place suggestions open', async () => {
    mountApp(locale);
    const input = await screen.findByRole('combobox', { name: t('journey.from') });
    fireEvent.focus(input);
    fireEvent.change(input, { target: { value: 'Alpha' } });
    await screen.findByRole('option', { name: /Alphaville/ }, WAIT);
    fireEvent.keyDown(input, { key: 'ArrowDown' });
    expect(input).toHaveAttribute('aria-activedescendant');
    await expectNoViolations();
  });

  it('journey with routes chosen', async () => {
    mountApp(locale);
    await pickJourney(locale);
    await screen.findByRole('combobox', { name: t('vehicle.market') }, WAIT);
    await expectNoViolations();
  });

  it('vehicle step, with the make and model search open', async () => {
    mountApp(
      locale,
      richLookups({
        search: () => Promise.resolve(ok({ matches: [{ make: 'Maker', model: 'Model T' }] })),
      }),
    );
    await pickJourney(locale);
    await pickVehicle(locale);
    await screen.findByRole('button', { name: t('vehicle.override') }, WAIT);
    await expectNoViolations();
    const search = screen.getByRole('combobox', { name: t('vehicle.search.label') });
    fireEvent.change(search, { target: { value: 'Mod' } });
    await screen.findByRole('option', { name: 'Maker Model T' }, WAIT);
    await expectNoViolations();
  });

  it('results with the comparison and the route-adjusted panel', async () => {
    mountApp(locale);
    await pickJourney(locale);
    await pickVehicle(locale);
    await finishAndSubmit(locale);
    const panel = await screen.findByRole('region', { name: t('prediction.heading') }, WAIT);
    await within(panel).findByText(t('prediction.contribution'), {}, WAIT);
    // Open every disclosure so that its content is checked too.
    for (const summary of document.querySelectorAll('summary')) fireEvent.click(summary);
    await expectNoViolations();
  });

  it('expenses open and the outdated result', async () => {
    mountApp(locale);
    await pickJourney(locale);
    await pickVehicle(locale);
    await finishAndSubmit(locale);
    fireEvent.click(screen.getByRole('button', { name: new RegExp(t('form.expenses.summary')) }));
    fireEvent.click(screen.getByRole('button', { name: t('form.expenses.add') }));
    fireEvent.change(byId(fieldDomId('expense.0.amount')), { target: { value: '4' } });
    await screen.findByText(t('results.outdated'));
    await expectNoViolations();
  });

  it('every lookup failing, with the manual fallbacks', async () => {
    mountApp(
      locale,
      richLookups({
        routes: () => Promise.resolve(down()),
        vehicles: () => Promise.resolve(down()),
        prices: () => Promise.resolve(down()),
      }),
    );
    await pickPlace(locale, 'journey.from', 'Alpha');
    await pickPlace(locale, 'journey.to', 'Beta');
    await waitFor(() => {
      expect(screen.getAllByRole('alert')).toHaveLength(3);
    }, WAIT);
    await expectNoViolations();
  });

  it('place search failing', async () => {
    mountApp(locale, richLookups({ places: () => Promise.resolve(down()) }));
    const input = await screen.findByRole('combobox', { name: t('journey.from') });
    fireEvent.focus(input);
    fireEvent.change(input, { target: { value: 'Alpha' } });
    await screen.findByRole('alert', {}, WAIT);
    await expectNoViolations();
  });

  it('manual distance with client-side errors', async () => {
    mountApp(locale);
    await screen.findByRole('combobox', { name: t('journey.from') });
    fireEvent.click(
      screen.getAllByRole('button', { name: t('journey.manual.instead') })[0] as HTMLElement,
    );
    const distance = await screen.findByRole('textbox', { name: t('form.distance.label') });
    expect(distance).toHaveFocus();
    fireEvent.click(screen.getByRole('button', { name: t('form.submit') }));
    await waitFor(() => {
      expect(document.querySelector('.error-summary')).toHaveFocus();
    });
    await expectNoViolations();
  });

  it('a failed submission', async () => {
    mountApp(locale, richLookups(), [{ kind: 'network_error', reason: 'timeout' }]);
    await pickJourney(locale);
    await pickVehicle(locale);
    fireEvent.click(await screen.findByRole('button', { name: t('price.use') }, WAIT));
    fireEvent.click(byId(`${fieldDomId('occupantCount')}-3`));
    fireEvent.click(screen.getByRole('button', { name: t('form.submit') }));
    expect(await screen.findByRole('alert', {}, WAIT)).toHaveTextContent(t('submit.problem.title'));
    await expectNoViolations();
  });

  it('the reference data failing', async () => {
    const api = fakeApi({ reference: [{ kind: 'network_error', reason: 'network' }] });
    render(
      <LocaleRoot initial={locale}>
        <App
          createApi={() => Promise.resolve(api)}
          createLookups={() => Promise.resolve(richLookups())}
        />
      </LocaleRoot>,
    );
    await screen.findByText(t('reference.error.title'), {}, WAIT);
    await expectNoViolations();
  });
});
