import { afterEach, describe, expect, it, vi } from 'vitest';
import { createHttpEvaluationApi, EVALUATIONS_PATH, REFERENCE_PATH } from './client';
import type { EvaluationRequest } from './types';
import { referenceData, resultOf } from '../test/fixtures';

const request = {
  trip: { distance: { value: '350', unit: 'km', source: { kind: 'user_entered' } } },
  vehicle: {
    energy_type: 'gasoline',
    consumption: { value: '6.5', unit: 'l_per_100km', source: { kind: 'user_entered' } },
    consumption_basis: 'official_rating',
  },
  energy_price: {
    amount: '1.80',
    currency: 'EUR',
    per_unit: 'l',
    source: { kind: 'user_entered' },
  },
  occupancy: { occupant_count: 3, cost_sharing_method: 'equal_including_driver' },
} satisfies EvaluationRequest;

const resultBody = resultOf('E1');

function jsonResponse(status: number, body: unknown, contentType = 'application/json'): Response {
  return new Response(JSON.stringify(body), { status, headers: { 'Content-Type': contentType } });
}

const problem = (status: number, code: string, extra: object = {}) => ({
  type: 'about:blank',
  title: 'Problem',
  status,
  code,
  ...extra,
});

function apiWith(response: Response | (() => Promise<Response>), timeoutMs?: number) {
  const fetchFn = vi.fn<typeof fetch>(
    typeof response === 'function' ? response : () => Promise.resolve(response),
  );
  const api = createHttpEvaluationApi({
    fetchFn,
    ...(timeoutMs === undefined ? {} : { timeoutMs }),
  });
  return { api, fetchFn };
}

afterEach(() => {
  vi.useRealTimers();
});

describe('createHttpEvaluationApi.evaluate', () => {
  it('POSTs JSON to the same-origin relative path', async () => {
    const { api, fetchFn } = apiWith(jsonResponse(200, resultBody));
    await api.evaluate(request);
    expect(fetchFn).toHaveBeenCalledTimes(1);
    const [url, init] = fetchFn.mock.calls[0] ?? [];
    expect(url).toBe('/api/v1/evaluations');
    expect(EVALUATIONS_PATH).toBe('/api/v1/evaluations');
    expect(init?.method).toBe('POST');
    expect(init?.credentials).toBe('same-origin');
    expect(new Headers(init?.headers).get('Content-Type')).toBe('application/json');
    expect(init?.body).toBe(JSON.stringify(request));
    expect(init?.signal).toBeInstanceOf(AbortSignal);
  });

  it('maps 200 to ok', async () => {
    const { api } = apiWith(jsonResponse(200, resultBody));
    expect(await api.evaluate(request)).toEqual({ kind: 'ok', origin: 'http', result: resultBody });
  });

  it.each([
    ['an empty object', {}],
    ['another service', { status: 'ok' }],
    ['a missing part', { ...resultBody, comparison: undefined }],
    ['a list that is not one', { ...resultBody, warnings: {} }],
  ])('does not show %s as a result', async (_name, body) => {
    const { api } = apiWith(jsonResponse(200, body));
    expect(await api.evaluate(request)).toEqual({ kind: 'unexpected_response', status: 200 });
    expect(await apiWith(jsonResponse(200, body)).api.getReference()).toEqual({
      kind: 'unexpected_response',
      status: 200,
    });
  });

  it('maps 422 validation_failed problem+json to validation_failed', async () => {
    const body = problem(422, 'validation_failed', {
      errors: [{ pointer: '/trip/distance/value', code: 'value_out_of_range' }],
    });
    const { api } = apiWith(jsonResponse(422, body, 'application/problem+json'));
    expect(await api.evaluate(request)).toEqual({
      kind: 'validation_failed',
      origin: 'http',
      problem: body,
    });
  });

  it('maps 500 problem+json to problem', async () => {
    const body = problem(500, 'internal_error');
    const { api } = apiWith(jsonResponse(500, body, 'application/problem+json; charset=utf-8'));
    expect(await api.evaluate(request)).toEqual({
      kind: 'problem',
      origin: 'http',
      status: 500,
      problem: body,
    });
  });

  it('maps 429 and 413 problems to problem', async () => {
    for (const [status, code] of [
      [429, 'rate_limited'],
      [413, 'payload_too_large'],
    ] as const) {
      const { api } = apiWith(
        jsonResponse(status, problem(status, code), 'application/problem+json'),
      );
      const outcome = await api.evaluate(request);
      expect(outcome.kind).toBe('problem');
    }
  });

  it('treats a 422 without an errors array as a generic problem', async () => {
    const body = problem(422, 'validation_failed');
    const { api } = apiWith(jsonResponse(422, body, 'application/problem+json'));
    expect((await api.evaluate(request)).kind).toBe('problem');
  });

  it('maps a non-JSON response (e.g. proxy 502 HTML) to unexpected_response', async () => {
    const { api } = apiWith(
      new Response('<html>Bad gateway</html>', {
        status: 502,
        headers: { 'Content-Type': 'text/html' },
      }),
    );
    expect(await api.evaluate(request)).toEqual({ kind: 'unexpected_response', status: 502 });
  });

  it('maps a malformed JSON body to unexpected_response', async () => {
    const { api } = apiWith(
      new Response('{not json', { status: 200, headers: { 'Content-Type': 'application/json' } }),
    );
    expect(await api.evaluate(request)).toEqual({ kind: 'unexpected_response', status: 200 });
  });

  it('keeps a problem with an unknown (future) problem code as unrecognized (Q-92)', async () => {
    const { api } = apiWith(
      jsonResponse(503, problem(503, 'service_paused'), 'application/problem+json'),
    );
    expect(await api.evaluate(request)).toEqual({
      kind: 'problem',
      origin: 'http',
      status: 503,
      problem: {
        type: 'about:blank',
        title: 'Problem',
        status: 503,
        code: 'unrecognized',
        received_code: 'service_paused',
      },
    });
  });

  it('keeps known field errors and surfaces unknown field-error codes per pointer (Q-92)', async () => {
    const body = problem(422, 'validation_failed', {
      errors: [
        { pointer: '/trip/distance/value', code: 'value_out_of_range', params: { max: '20000' } },
        { pointer: '/energy_price/amount', code: 'price_not_plausible', params: { x: '1' } },
        { pointer: '/occupancy/occupant_count', code: 'Some free text <b>' },
      ],
    });
    const { api } = apiWith(jsonResponse(422, body, 'application/problem+json'));
    const outcome = await api.evaluate(request);
    expect(outcome.kind).toBe('validation_failed');
    if (outcome.kind !== 'validation_failed') return;
    expect(outcome.problem.errors).toEqual([
      { pointer: '/trip/distance/value', code: 'value_out_of_range', params: { max: '20000' } },
      {
        pointer: '/energy_price/amount',
        code: 'unrecognized',
        received_code: 'price_not_plausible',
      },
      // Not a plain code token: the text is never echoed.
      { pointer: '/occupancy/occupant_count', code: 'unrecognized' },
    ]);
  });

  it('still rejects problem bodies missing required members or with malformed errors', async () => {
    for (const body of [
      { title: 'x', status: 500, code: 'internal_error' },
      problem(422, 'validation_failed', { errors: 'nope' }),
      problem(422, 'validation_failed', { errors: [{ code: 'required' }] }),
      problem(500, 42 as unknown as string),
    ]) {
      const { api } = apiWith(jsonResponse(422, body, 'application/problem+json'));
      expect(await api.evaluate(request)).toEqual({ kind: 'unexpected_response', status: 422 });
    }
  });

  it('drops field-error params that are not string maps, keeping the error', async () => {
    const body = problem(422, 'validation_failed', {
      errors: [{ pointer: '/x', code: 'required', params: { n: 1 } }],
    });
    const outcome = await apiWith(jsonResponse(422, body, 'application/problem+json')).api.evaluate(
      request,
    );
    expect(outcome).toMatchObject({
      kind: 'validation_failed',
      problem: { errors: [{ pointer: '/x', code: 'required' }] },
    });
    if (outcome.kind === 'validation_failed') {
      expect(outcome.problem.errors[0]).not.toHaveProperty('params');
    }
  });

  it('maps a fetch rejection to network_error/network', async () => {
    const { api } = apiWith(() => Promise.reject(new TypeError('Failed to fetch')));
    expect(await api.evaluate(request)).toEqual({ kind: 'network_error', reason: 'network' });
  });

  it('aborts after the timeout and maps it to network_error/timeout', async () => {
    vi.useFakeTimers();
    let receivedSignal: AbortSignal | undefined;
    // A fetch that never settles unless aborted, like a hung backend.
    const fetchFn = vi.fn<typeof fetch>(
      (_input, init) =>
        new Promise<Response>((_resolve, reject) => {
          receivedSignal = init?.signal ?? undefined;
          receivedSignal?.addEventListener('abort', () => {
            reject(new DOMException('Aborted', 'AbortError'));
          });
        }),
    );
    const slowApi = createHttpEvaluationApi({ fetchFn, timeoutMs: 1_000 });
    const pending = slowApi.evaluate(request);
    await vi.advanceTimersByTimeAsync(999);
    expect(receivedSignal?.aborted).toBe(false);
    await vi.advanceTimersByTimeAsync(1);
    expect(await pending).toEqual({ kind: 'network_error', reason: 'timeout' });
    expect(receivedSignal?.aborted).toBe(true);
  });
});

describe('createHttpEvaluationApi.getReference', () => {
  it('GETs the same-origin reference path and maps 200 to ok', async () => {
    const data = referenceData();
    const { api, fetchFn } = apiWith(jsonResponse(200, data));
    expect(await api.getReference()).toEqual({ kind: 'ok', origin: 'http', data });
    const [url, init] = fetchFn.mock.calls[0] ?? [];
    expect(url).toBe(REFERENCE_PATH);
    expect(url).toBe('/api/v1/reference');
    expect(init?.method).toBe('GET');
  });

  it('maps 500 to problem and network failures to network_error', async () => {
    const body = problem(500, 'internal_error');
    expect(
      await apiWith(jsonResponse(500, body, 'application/problem+json')).api.getReference(),
    ).toEqual({
      kind: 'problem',
      origin: 'http',
      status: 500,
      problem: body,
    });
    const failing = apiWith(() => Promise.reject(new TypeError('offline')));
    expect(await failing.api.getReference()).toEqual({ kind: 'network_error', reason: 'network' });
  });
});
