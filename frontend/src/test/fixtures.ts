// Test helpers: contract fixtures (synthetic data) and a scriptable fake EvaluationApi.
import { readdirSync, readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import type {
  EvaluateOutcome,
  EvaluationApi,
  EvaluationRequest,
  EvaluationResult,
  ReferenceData,
  ReferenceOutcome,
} from '../api/types';

const fixturesDir = resolve(process.cwd(), '../contracts/fixtures/evaluations');

interface EvaluationFixture {
  id: string;
  request: EvaluationRequest;
  expected_status: number;
  expected: unknown;
}

function readFixture(name: string): unknown {
  return JSON.parse(readFileSync(resolve(fixturesDir, name), 'utf8'));
}

const files = readdirSync(fixturesDir).filter((name) => name.endsWith('.json'));

export function fixture(id: string): EvaluationFixture {
  const prefix = `${id.toLowerCase().replace(/^([ex])(\d)$/, '$10$2')}-`;
  const file = files.find((name) => name.startsWith(prefix));
  if (file === undefined) throw new Error(`No fixture ${id}`);
  return readFixture(file) as EvaluationFixture;
}

/** The fixture's request without `additional_expenses` (the form omits an empty list). */
export function requestWithoutExpenses(id: string): EvaluationRequest {
  const request = { ...fixture(id).request };
  delete request.additional_expenses;
  return request;
}

/** Element at `index`, failing the test clearly if it does not exist. */
export function at<T>(items: readonly T[], index: number): T {
  const item = items[index];
  if (item === undefined) throw new Error(`No item at index ${String(index)}`);
  return item;
}

export function resultOf(id: string): EvaluationResult {
  const data = fixture(id);
  if (data.expected_status !== 200) throw new Error(`${id} is not a 200 fixture`);
  return data.expected as EvaluationResult;
}

/** All 200 fixtures' ids, e.g. E1, E2, ... */
export function successFixtureIds(): string[] {
  return files
    .filter((name) => name.startsWith('e'))
    .map((name) => readFixture(name) as EvaluationFixture)
    .filter((data) => data.expected_status === 200)
    .map((data) => data.id);
}

export function referenceData(): ReferenceData {
  const file = readFixture('r01-reference-data.json') as {
    expected: Omit<ReferenceData, 'currencies'>;
    expected_currencies_subset: ReferenceData['currencies'];
  };
  return { ...file.expected, currencies: file.expected_currencies_subset };
}

export interface FakeApi extends EvaluationApi {
  requests: EvaluationRequest[];
  /** One entry per getReference() call. */
  referenceCalls: true[];
}

/**
 * A fake API whose outcomes are scripted per call. When the scripts run out, the last outcome is
 * repeated. Outcomes may be promises, so tests can hold a request in flight.
 */
export function fakeApi(options: {
  reference?: (ReferenceOutcome | Promise<ReferenceOutcome>)[];
  evaluate?: (EvaluateOutcome | Promise<EvaluateOutcome>)[];
}): FakeApi {
  const referenceQueue = [
    ...(options.reference ?? [{ kind: 'ok', origin: 'http', data: referenceData() }]),
  ];
  const evaluateQueue = [...(options.evaluate ?? [])];
  const api: FakeApi = {
    requests: [],
    referenceCalls: [],
    getReference() {
      api.referenceCalls.push(true);
      const next = referenceQueue.length > 1 ? referenceQueue.shift() : referenceQueue[0];
      if (next === undefined) throw new Error('No reference outcome scripted');
      return Promise.resolve(next);
    },
    evaluate(request) {
      api.requests.push(request);
      const next = evaluateQueue.length > 1 ? evaluateQueue.shift() : evaluateQueue[0];
      if (next === undefined) throw new Error('No evaluate outcome scripted');
      return Promise.resolve(next);
    },
  };
  return api;
}
