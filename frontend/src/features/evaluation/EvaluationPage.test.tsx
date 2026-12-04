import { act, fireEvent, screen, waitFor, within } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import type { EvaluateOutcome, ReferenceOutcome } from '../../api/types';
import { App } from '../../App';
import {
  at,
  fakeApi,
  referenceData,
  requestWithoutExpenses,
  resultOf,
  type FakeApi,
} from '../../test/fixtures';
import { formatDecimal } from '../../format';
import { fakeLookups } from '../../test/lookups';
import { renderWithIntl } from '../../test/render';
import { OCCUPANT_OPTIONS } from './form/formState';

const OK_REFERENCE: ReferenceOutcome = { kind: 'ok', origin: 'http', data: referenceData() };

function mount(api: FakeApi) {
  const lookups = fakeLookups();
  return renderWithIntl(
    <App createApi={() => Promise.resolve(api)} createLookups={() => Promise.resolve(lookups)} />,
  );
}

function enterDistanceMyself() {
  fireEvent.click(at(screen.getAllByRole('button', { name: 'Enter the distance yourself' }), 0));
}

/** The fully manual path: typed distance and typed vehicle figures. */
async function renderApp(api: FakeApi) {
  const view = mount(api);
  await screen.findByRole('combobox', { name: 'From' });
  enterDistanceMyself();
  await screen.findByRole('button', { name: 'Estimate the contribution' });
  fireEvent.click(await screen.findByRole('button', { name: /My car isn’t listed/ }));
  return view;
}

function textbox(name: string | RegExp) {
  return screen.getByRole('textbox', { name });
}

function type(name: string | RegExp, value: string) {
  fireEvent.change(textbox(name), { target: { value } });
}

/** Enters the E1 trip: 350 km, petrol 6.5 L/100 km official, EUR 1.80/L, 3 people, 15.00. */
function fillE1() {
  type('Distance', '350');
  type('Consumption', '6.5');
  fireEvent.click(screen.getByRole('radio', { name: /^Official rating/ }));
  type('Price', '1.80');
  fireEvent.change(screen.getByRole('combobox', { name: 'Currency' }), {
    target: { value: 'EUR' },
  });
  fireEvent.click(screen.getByRole('radio', { name: '3' }));
  type(/^Price per passenger/, '15.00');
}

function submit() {
  fireEvent.click(
    screen.getByRole('button', { name: /Estimate the contribution|Update the estimate/ }),
  );
}

const E1_REQUEST = requestWithoutExpenses('E1');
const E1_OK: EvaluateOutcome = { kind: 'ok', origin: 'http', result: resultOf('E1') };

function expectE1InputsKept() {
  expect(textbox('Distance')).toHaveValue('350');
  expect(textbox('Consumption')).toHaveValue('6.5');
  expect(textbox('Price')).toHaveValue('1.80');
  expect(textbox(/^Price per passenger/)).toHaveValue('15.00');
  expect(screen.getByRole('radio', { name: '3' })).toBeChecked();
  expect(screen.getByRole('radio', { name: /^Official rating/ })).toBeChecked();
}

describe('reference data', () => {
  it('shows a loading state, then the form built from the reference data', async () => {
    let resolve: (outcome: ReferenceOutcome) => void = () => undefined;
    const pending = new Promise<ReferenceOutcome>((r) => {
      resolve = r;
    });
    const api = fakeApi({ reference: [pending] });
    mount(api);
    // The landing is usable before the reference data arrives.
    expect(await screen.findByRole('heading', { name: 'How it works' })).toBeInTheDocument();
    enterDistanceMyself();
    expect(await screen.findByText('Loading the evaluator…')).toBeInTheDocument();
    await act(async () => {
      resolve(OK_REFERENCE);
      await pending;
    });
    expect(await screen.findByRole('heading', { name: 'Your trip' })).toBeInTheDocument();
    expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent(
      'Share the ride. See how the numbers add up.',
    );
    fireEvent.click(await screen.findByRole('button', { name: /My car isn’t listed/ }));
    // No currency is guessed.
    expect(screen.getByRole('combobox', { name: 'Currency' })).toHaveValue('');
    expect(screen.getByRole('contentinfo')).toHaveTextContent(
      'Methodology 1.0.0 · API contract 1.0.0',
    );
    // energy types and the default method come from the reference
    for (const name of ['Petrol', 'Diesel', 'LPG', 'Electric']) {
      expect(screen.getByRole('radio', { name })).toBeInTheDocument();
    }
    expect(screen.getByRole('radio', { name: /^Everyone shares/ })).toBeChecked();
    expect(
      screen.getByRole('radio', { name: /^Everyone shares/ }).closest('.choice'),
    ).toHaveTextContent('Default');
    expect(screen.queryByRole('heading', { name: 'Your estimate' })).toBeNull();
  });

  it.each([
    [
      { kind: 'network_error', reason: 'network' } as const,
      /make sure the backend service is started/,
    ],
    [{ kind: 'network_error', reason: 'timeout' } as const, /took too long/],
    [{ kind: 'unexpected_response', status: 502 } as const, /did not return the information/],
  ])('explains a failure (%o) and retries', async (failure, message) => {
    const api = fakeApi({ reference: [failure, OK_REFERENCE] });
    mount(api);
    const alert = await screen.findByRole('alert');
    expect(alert).toHaveTextContent('Can’t reach the evaluation service');
    expect(alert).toHaveTextContent(message);
    fireEvent.click(within(alert).getByRole('button', { name: 'Try again' }));
    expect(await screen.findByRole('heading', { name: 'How it works' })).toBeInTheDocument();
    expect(api.referenceCalls).toHaveLength(2);
  });
});

describe('form behaviour', () => {
  it('shows the passenger count for the chosen occupancy (driver included)', async () => {
    await renderApp(fakeApi({}));
    expect(
      screen.getByText('Choose the total number of people, counting the driver.'),
    ).toBeInTheDocument();
    fireEvent.click(screen.getByRole('radio', { name: '2' }));
    expect(screen.getByText('The driver and 1 passenger')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('radio', { name: '5' }));
    expect(screen.getByText('The driver and 4 passengers')).toBeInTheDocument();
  });

  it('resets the units when the energy type changes', async () => {
    await renderApp(fakeApi({}));
    const unit = screen.getByRole('combobox', { name: 'Consumption unit' });
    fireEvent.change(unit, { target: { value: 'mpg_us' } });
    expect(unit).toHaveValue('mpg_us');
    fireEvent.click(screen.getByRole('radio', { name: 'Electric' }));
    expect(screen.getByRole('combobox', { name: 'Consumption unit' })).toHaveValue('kwh_per_100km');
    expect(screen.getByRole('combobox', { name: 'Per' })).toHaveValue('kwh');
    expect(textbox('Consumption')).toHaveAccessibleDescription(
      'Typical cars use 8.00–40.00 kWh/100 km.',
    );
  });

  it('adds expenses in the price currency, warns against entering fuel, and removes them', async () => {
    const api = fakeApi({ evaluate: [E1_OK] });
    await renderApp(api);
    fillE1();
    fireEvent.click(screen.getByRole('button', { name: /Tolls, parking and ferries/ }));
    expect(screen.getByText(/Don’t enter fuel or charging here/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Add an expense' }));
    fireEvent.click(screen.getByRole('button', { name: 'Add an expense' }));
    const amounts = screen.getAllByRole('textbox', { name: 'Amount' });
    fireEvent.change(at(amounts, 0), { target: { value: ' 4.50 ' } });
    fireEvent.change(at(amounts, 1), { target: { value: '2' } });
    fireEvent.change(at(screen.getAllByRole('combobox', { name: 'Type' }), 1), {
      target: { value: 'ferry' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Remove expense 1' }));
    submit();
    await waitFor(() => {
      expect(api.requests).toHaveLength(1);
    });
    expect(api.requests[0]?.additional_expenses).toEqual([
      { kind: 'ferry', amount: '2', currency: 'EUR', source: { kind: 'user_entered' } },
    ]);
  });

  it('stops offering new expense rows at the reference limit', async () => {
    await renderApp(fakeApi({}));
    fireEvent.click(screen.getByRole('button', { name: /Tolls, parking and ferries/ }));
    for (let added = 0; added < 10; added++) {
      fireEvent.click(screen.getByRole('button', { name: 'Add an expense' }));
    }
    expect(screen.queryByRole('button', { name: 'Add an expense' })).toBeNull();
    expect(screen.getByRole('region', { name: 'Other trip expenses' })).toHaveTextContent(
      'You can add up to 10 expenses.',
    );
  });
});

describe('submission', () => {
  it('sends exactly the contract request and shows the result, moving focus to it', async () => {
    const api = fakeApi({ evaluate: [E1_OK] });
    await renderApp(api);
    fillE1();
    submit();
    const heading = await screen.findByRole('heading', { name: 'Your estimate' });
    expect(api.requests).toEqual([E1_REQUEST]);
    await waitFor(() => {
      expect(heading).toHaveFocus();
    });
    expect(
      screen.getByText('This offer is within the estimated cost-sharing contribution range.'),
    ).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Update the estimate' })).toBeInTheDocument();
  });

  it('marks the result as outdated after an edit, and current again after re-submitting', async () => {
    const api = fakeApi({ evaluate: [E1_OK] });
    await renderApp(api);
    fillE1();
    submit();
    await screen.findByRole('heading', { name: 'Your estimate' });
    expect(screen.queryByText(/Inputs changed/)).toBeNull();
    type('Distance', '351');
    expect(screen.getByText(/Inputs changed — update the estimate/)).toBeInTheDocument();
    type('Distance', '350');
    expect(screen.queryByText(/Inputs changed/)).toBeNull();
    type('Distance', '360');
    submit();
    await waitFor(() => {
      expect(api.requests).toHaveLength(2);
    });
    await waitFor(() => {
      expect(screen.queryByText(/Inputs changed/)).toBeNull();
    });
  });

  it('marks empty required fields without calling the API, with a linked error summary', async () => {
    const api = fakeApi({});
    await renderApp(api);
    submit();
    const summary = await screen.findByRole('heading', { name: 'Please check 6 fields' });
    expect(api.requests).toHaveLength(0);
    const box = summary.closest('.error-summary');
    await waitFor(() => {
      expect(box).toHaveFocus();
    });
    const links = within(box as HTMLElement).getAllByRole('link');
    expect(links.map((link) => link.textContent)).toEqual([
      'Distance: Enter a value.',
      'Consumption: Enter a value.',
      'Source of the consumption figure: Choose an option.',
      'Fuel or energy price: Enter a value.',
      'Price currency: Choose an option.',
      'People in the car: Choose an option.',
    ]);
    const distance = textbox('Distance');
    expect(distance).toHaveAttribute('aria-invalid', 'true');
    expect(distance).toHaveAccessibleDescription(/Enter a value\./);
    fireEvent.click(at(links, 0));
    expect(distance).toHaveFocus();
    // editing a field clears its own error only
    type('Distance', '10');
    expect(distance).not.toHaveAttribute('aria-invalid');
    expect(textbox('Consumption')).toHaveAttribute('aria-invalid', 'true');
  });

  it('maps 422 pointers to fields; unmapped and unrecognized errors get generic messages', async () => {
    const api = fakeApi({
      evaluate: [
        {
          kind: 'validation_failed',
          origin: 'http',
          problem: {
            type: 'about:blank',
            title: 'Validation failed',
            status: 422,
            code: 'validation_failed',
            errors: [
              {
                pointer: '/trip/distance/value',
                code: 'value_out_of_range',
                params: { min: '0', max: '20000' },
              },
              { pointer: '/energy_price/observed_on', code: 'date_in_future' },
              { pointer: '/advertised_price/amount', code: 'too_many_decimal_places' },
              { pointer: '/notes', code: 'unknown_field' },
              {
                pointer: '/vehicle/consumption/value',
                code: 'unrecognized',
                received_code: 'new_rule',
              },
            ],
          },
        },
      ],
    });
    await renderApp(api);
    fillE1();
    submit();
    const summary = await screen.findByRole('heading', { name: 'Please check 5 fields' });
    const box = summary.closest('.error-summary') as HTMLElement;
    expect(box).toHaveTextContent('Distance: Enter a value between 0 and 20,000.');
    expect(box).toHaveTextContent('Date the price was seen: This date is in the future.');
    expect(box).toHaveTextContent(
      'Advertised price: This currency does not use that many decimal places.',
    );
    expect(box).toHaveTextContent('Other: This field is not accepted by the evaluation service.');
    expect(box).toHaveTextContent('Consumption: This value was not accepted.');
    expect(within(box).getAllByRole('link')).toHaveLength(4);
    expect(textbox(/^Price per passenger/)).toHaveAttribute('aria-invalid', 'true');
    expect(screen.getByLabelText(/Date the price was seen/)).toHaveAccessibleDescription(
      /This date is in the future/,
    );
    expectE1InputsKept();
  });

  it.each([
    [
      {
        kind: 'problem',
        origin: 'http',
        status: 429,
        problem: { type: 'about:blank', title: 't', status: 429, code: 'rate_limited' },
      },
      /Too many requests in a short time/,
      true,
    ],
    [
      {
        kind: 'problem',
        origin: 'http',
        status: 500,
        problem: { type: 'about:blank', title: 't', status: 500, code: 'internal_error' },
      },
      /Something went wrong in the evaluation service/,
      true,
    ],
    [
      {
        kind: 'problem',
        origin: 'http',
        status: 413,
        problem: { type: 'about:blank', title: 't', status: 413, code: 'payload_too_large' },
      },
      /Remove some expenses/,
      false,
    ],
    [
      {
        kind: 'problem',
        origin: 'http',
        status: 418,
        problem: {
          type: 'about:blank',
          title: 't',
          status: 418,
          code: 'unrecognized',
          received_code: 'teapot',
        },
      },
      /does not recognise/,
      true,
    ],
    [{ kind: 'network_error', reason: 'timeout' }, /took too long to respond/, true],
    [{ kind: 'network_error', reason: 'network' }, /Can’t reach the evaluation service/, true],
    [{ kind: 'unexpected_response', status: 502 }, /could not read \(HTTP 502\)/, true],
  ] as [EvaluateOutcome, RegExp, boolean][])(
    'shows %o as an alert, keeps every input and offers a retry',
    async (failure, message, retry) => {
      const api = fakeApi({ evaluate: [failure, E1_OK] });
      await renderApp(api);
      fillE1();
      submit();
      const alert = await screen.findByRole('alert');
      expect(alert).toHaveTextContent('The estimate could not be calculated');
      expect(alert).toHaveTextContent(message);
      expectE1InputsKept();
      const retryButton = within(alert).queryByRole('button', { name: 'Try again' });
      if (!retry) {
        expect(retryButton).toBeNull();
        return;
      }
      if (retryButton === null) throw new Error('missing retry');
      fireEvent.click(retryButton);
      expect(await screen.findByRole('heading', { name: 'Your estimate' })).toBeInTheDocument();
      expect(screen.queryByRole('alert')).toBeNull();
      expect(api.requests).toEqual([E1_REQUEST, E1_REQUEST]);
    },
  );

  it('labels a mock_error clearly as mock mode', async () => {
    const api = fakeApi({
      evaluate: [{ kind: 'mock_error', message: 'MOCK: no fixture matches' }],
    });
    await renderApp(api);
    fillE1();
    submit();
    const alert = await screen.findByRole('alert');
    expect(alert).toHaveTextContent('Mock mode — no matching example');
    expect(alert).toHaveTextContent('MOCK: no fixture matches');
  });

  it('prevents double submission and shows progress while a request is in flight', async () => {
    let resolve: (outcome: EvaluateOutcome) => void = () => undefined;
    const pending = new Promise<EvaluateOutcome>((r) => {
      resolve = r;
    });
    const api = fakeApi({ evaluate: [pending] });
    await renderApp(api);
    fillE1();
    submit();
    const button = await screen.findByRole('button', { name: 'Calculating…' });
    expect(button).toHaveAttribute('aria-disabled', 'true');
    fireEvent.click(button);
    fireEvent.submit(button.closest('form') as HTMLFormElement);
    expect(api.requests).toHaveLength(1);
    expect(button.closest('form')).toHaveAttribute('aria-busy', 'true');
    expect(screen.getByRole('region', { name: 'Estimate results' })).toHaveAttribute(
      'aria-busy',
      'true',
    );
    await act(async () => {
      resolve(E1_OK);
      await pending;
    });
    expect(await screen.findByRole('heading', { name: 'Your estimate' })).toBeInTheDocument();
    expect(screen.getByRole('region', { name: 'Estimate results' })).toHaveAttribute(
      'aria-busy',
      'false',
    );
  });

  it('keeps the previous result (marked outdated) when a later submission fails', async () => {
    const api = fakeApi({ evaluate: [E1_OK, { kind: 'network_error', reason: 'network' }] });
    await renderApp(api);
    fillE1();
    submit();
    await screen.findByRole('heading', { name: 'Your estimate' });
    type('Distance', '400');
    submit();
    await screen.findByRole('alert');
    expect(screen.getByRole('heading', { name: 'Your estimate' })).toBeInTheDocument();
    expect(screen.getByText(/Inputs changed/)).toBeInTheDocument();
  });

  it('writes nothing to web storage', async () => {
    const setItem = vi.spyOn(Storage.prototype, 'setItem');
    const api = fakeApi({ evaluate: [E1_OK] });
    await renderApp(api);
    fillE1();
    submit();
    await screen.findByRole('heading', { name: 'Your estimate' });
    expect(setItem).not.toHaveBeenCalled();
    expect(window.localStorage).toHaveLength(0);
    expect(window.sessionStorage).toHaveLength(0);
  });
});

describe('review findings: names, ranges and live regions', () => {
  it('U-08: the two currency selects have distinct names', async () => {
    await renderApp(fakeApi({}));
    expect(screen.getByRole('combobox', { name: 'Currency' })).toBeInTheDocument();
    expect(screen.getByRole('combobox', { name: 'Advertised price currency' })).toBeInTheDocument();
  });

  it('U-08: the result region does not share its name with the form section', async () => {
    await renderApp(fakeApi({ evaluate: [E1_OK] }));
    fillE1();
    submit();
    await screen.findByRole('heading', { name: 'Your estimate' });
    expect(screen.getAllByRole('region', { name: 'Advertised price' })).toHaveLength(1);
    expect(
      screen.getByRole('region', { name: 'Comparison with the advertised price' }),
    ).toBeInTheDocument();
  });

  it('U-09: the literal occupant options end at the reference bounds', () => {
    const { bounds } = referenceData();
    expect(OCCUPANT_OPTIONS[0].occupantCount).toBe(bounds.occupant_count_min);
    expect(OCCUPANT_OPTIONS.at(-1)?.occupantCount).toBe(bounds.occupant_count_max);
  });

  it('U-10: a rejected consumption shows the accepted range of the selected unit', async () => {
    const api = fakeApi({
      evaluate: [
        {
          kind: 'validation_failed',
          origin: 'http',
          problem: {
            type: 'about:blank',
            title: 'Validation failed',
            status: 422,
            code: 'validation_failed',
            errors: [{ pointer: '/vehicle/consumption/value', code: 'value_out_of_range' }],
          },
        },
      ],
    });
    await renderApp(api);
    fillE1();
    submit();
    await screen.findByRole('heading', { name: 'Please check one field' });
    const unit = referenceData().consumption_units.find((u) => u.unit === 'l_per_100km');
    if (unit === undefined) throw new Error('missing unit');
    const format = (value: string) => formatDecimal(value, 'en');
    const message = `Enter a value between ${format(unit.hard_min)} and ${format(unit.hard_max)}.`;
    expect(textbox('Consumption')).toHaveAccessibleDescription(new RegExp(message));
    expect(screen.getByRole('link', { name: `Consumption: ${message}` })).toBeInTheDocument();
  });

  it('U-11: live regions exist before they receive their first update', async () => {
    const pending = new Promise<EvaluateOutcome>(() => undefined);
    await renderApp(fakeApi({ evaluate: [pending] }));
    const hint = screen.getByText('Choose the total number of people, counting the driver.');
    expect(hint).toHaveAttribute('aria-live', 'polite');
    const region = screen.getByRole('region', { name: 'Estimate results' });
    const status = within(region).getByRole('status');
    expect(status).toBeEmptyDOMElement();
    fillE1();
    expect(hint).toHaveTextContent('The driver and 2 passengers');
    submit();
    await waitFor(() => {
      expect(status).toHaveTextContent('Updating the estimate…');
    });
  });
});
