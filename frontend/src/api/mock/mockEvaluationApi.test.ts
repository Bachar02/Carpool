import { readdirSync, readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { describe, expect, it } from 'vitest';
import type { EvaluationRequest } from '../types';
import {
  createMockEvaluationApi,
  jsonDeepEqual,
  mockEvaluationFixtures,
  type MockEvaluationFixture,
} from './mockEvaluationApi';

// Tests run from frontend/ (npm test); import.meta.url is not a file: URL under jsdom.
const fixturesDir = resolve(process.cwd(), '../contracts/fixtures/evaluations');

interface ReferenceFixture {
  expected: Record<string, unknown>;
  expected_currencies_subset: { code: string; minor_units: number }[];
  excluded_currencies: string[];
}

const readJson = (name: string): unknown =>
  JSON.parse(readFileSync(resolve(fixturesDir, name), 'utf8'));
const asRequest = (fixture: MockEvaluationFixture) => fixture.request as EvaluationRequest;
const errorSet = (errors: readonly { pointer: string; code: string }[]) =>
  errors.map(({ pointer, code }) => `${pointer} ${code}`).sort();

describe('mockEvaluationApi fixture loading', () => {
  it('loads every evaluation fixture in the contract directory (54) plus R01', () => {
    const files = readdirSync(fixturesDir).filter((name) => name.endsWith('.json'));
    expect(files).toHaveLength(55);
    expect(files).toContain('r01-reference-data.json');
    expect(mockEvaluationFixtures).toHaveLength(54);
    expect(mockEvaluationFixtures.filter((f) => f.expected_status === 200)).toHaveLength(29);
    expect(mockEvaluationFixtures.filter((f) => f.expected_status === 422)).toHaveLength(25);
  });
});

describe('mockEvaluationApi.evaluate replays every fixture', () => {
  it.each(mockEvaluationFixtures.map((fixture) => [fixture.id, fixture] as const))(
    '%s',
    async (_id, fixture) => {
      const api = createMockEvaluationApi({ evaluatedAt: fixture.evaluated_at });
      const outcome = await api.evaluate(asRequest(fixture));

      if (fixture.expected_status === 200) {
        expect(outcome).toEqual({ kind: 'ok', origin: 'mock', result: fixture.expected });
        return;
      }
      const expected = fixture.expected as {
        status: number;
        code: string;
        errors: { pointer: string; code: string }[];
      };
      expect(outcome.kind).toBe('validation_failed');
      if (outcome.kind !== 'validation_failed') return;
      expect(outcome.origin).toBe('mock');
      expect(outcome.problem.status).toBe(422);
      expect(outcome.problem.code).toBe(expected.code);
      expect(outcome.problem.title).toMatch(/^MOCK/);
      expect(errorSet(outcome.problem.errors)).toEqual(errorSet(expected.errors));
    },
  );

  it('matches without a clock when the request is unique (all fixtures except E28/E29)', async () => {
    const api = createMockEvaluationApi();
    const shared = new Set(['E28', 'E29']);
    for (const fixture of mockEvaluationFixtures.filter((f) => !shared.has(f.id))) {
      const outcome = await api.evaluate(asRequest(fixture));
      expect(outcome.kind, fixture.id).toBe(
        fixture.expected_status === 200 ? 'ok' : 'validation_failed',
      );
    }
  });

  it('reports E28/E29 (identical requests) as ambiguous without the evaluatedAt option', async () => {
    const e28 = mockEvaluationFixtures.find((f) => f.id === 'E28');
    expect(e28).toBeDefined();
    if (e28 === undefined) return;
    const outcome = await createMockEvaluationApi().evaluate(asRequest(e28));
    expect(outcome.kind).toBe('mock_error');
    if (outcome.kind === 'mock_error') {
      expect(outcome.message).toMatch(/^MOCK: fixtures E28, E29 share this request/);
    }
  });

  it('returns a clearly labelled MOCK error for a request no fixture matches', async () => {
    const e1 = mockEvaluationFixtures.find((f) => f.id === 'E1');
    if (e1 === undefined) throw new Error('E1 missing');
    const request = structuredClone(asRequest(e1));
    request.trip.distance.value = '351';
    const outcome = await createMockEvaluationApi().evaluate(request);
    expect(outcome).toEqual({
      kind: 'mock_error',
      message: expect.stringMatching(/^MOCK: no contract fixture/) as unknown,
    });
  });

  it('ignores key order and undefined members (wire semantics)', async () => {
    const e1 = mockEvaluationFixtures.find((f) => f.id === 'E1');
    if (e1 === undefined) throw new Error('E1 missing');
    const original = asRequest(e1);
    const reordered = {
      occupancy: original.occupancy,
      advertised_price: original.advertised_price,
      energy_price: original.energy_price,
      vehicle: original.vehicle,
      trip: original.trip,
      additional_expenses: original.additional_expenses,
      unused: undefined,
    } as unknown as EvaluationRequest;
    expect((await createMockEvaluationApi().evaluate(reordered)).kind).toBe('ok');
  });

  it('returns copies, so callers cannot corrupt the shared fixtures', async () => {
    const e1 = mockEvaluationFixtures.find((f) => f.id === 'E1');
    if (e1 === undefined) throw new Error('E1 missing');
    const api = createMockEvaluationApi();
    const first = await api.evaluate(asRequest(e1));
    if (first.kind !== 'ok') throw new Error('expected ok');
    first.result.currency = 'XXX';
    const second = await api.evaluate(asRequest(e1));
    expect(second).toEqual({ kind: 'ok', origin: 'mock', result: e1.expected });
  });
});

describe('mockEvaluationApi.getReference', () => {
  it('serves R01 with currencies from expected_currencies_subset, labelled as mock', async () => {
    const r01 = readJson('r01-reference-data.json') as ReferenceFixture;
    const outcome = await createMockEvaluationApi().getReference();
    expect(outcome.kind).toBe('ok');
    if (outcome.kind !== 'ok') return;
    expect(outcome.origin).toBe('mock');
    expect(outcome.data).toEqual({ ...r01.expected, currencies: r01.expected_currencies_subset });
    const codes = outcome.data.currencies.map((currency) => currency.code);
    for (const excluded of r01.excluded_currencies) expect(codes).not.toContain(excluded);
  });
});

describe('jsonDeepEqual', () => {
  it('treats arrays as ordered and objects as unordered', () => {
    expect(jsonDeepEqual({ a: [1, 2], b: 'x' }, { b: 'x', a: [1, 2] })).toBe(true);
    expect(jsonDeepEqual([1, 2], [2, 1])).toBe(false);
    expect(jsonDeepEqual({ a: 1 }, { a: 1, b: 2 })).toBe(false);
    expect(jsonDeepEqual({ a: '3' }, { a: 3 })).toBe(false);
    expect(jsonDeepEqual(null, {})).toBe(false);
  });
});
