/**
 * MOCK EvaluationApi backed by the contract fixtures (contracts/fixtures/evaluations/*.json).
 *
 * SYNTHETIC DATA - for local development (`npm run dev:mock`) and tests only. It does not
 * calculate or validate anything: it replays the fixture whose `request` deep-equals the given
 * request (with JSON semantics, so `3.0` and `3` are the same token - the backend's strict-integer
 * rule from fixture X12 is a server-only check, review Q-49). Unknown requests produce a
 * `mock_error` outcome, never an invented result.
 */
import { isValidationProblem } from '../problem';
import type {
  EvaluateOutcome,
  EvaluationApi,
  EvaluationRequest,
  EvaluationResult,
  Problem,
  ReferenceData,
  ReferenceOutcome,
} from '../types';

/** One `e*`/`x*` contract fixture (see contracts/fixtures/README.md). */
export interface MockEvaluationFixture {
  id: string;
  title: string;
  evaluated_at: string;
  request: unknown;
  expected_status: 200 | 422;
  expected: unknown;
}

interface ReferenceFixtureFile {
  id: string;
  expected: Omit<ReferenceData, 'currencies'> & { currencies: unknown };
  expected_currencies_subset: ReferenceData['currencies'];
}

const fixtureFiles = import.meta.glob<unknown>(
  '../../../../contracts/fixtures/evaluations/*.json',
  { eager: true, import: 'default' },
);

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

function fixtureError(path: string, reason: string): Error {
  return new Error(`MOCK: contract fixture ${path} is not usable by the mock API: ${reason}`);
}

function loadFixtures(): {
  evaluations: MockEvaluationFixture[];
  reference: ReferenceFixtureFile;
} {
  const evaluations: MockEvaluationFixture[] = [];
  let reference: ReferenceFixtureFile | undefined;

  for (const [path, file] of Object.entries(fixtureFiles).sort(([a], [b]) => a.localeCompare(b))) {
    if (!isRecord(file) || typeof file['id'] !== 'string') throw fixtureError(path, 'missing id');
    if (file['id'] === 'R01') {
      if (!isRecord(file['expected']) || !Array.isArray(file['expected_currencies_subset'])) {
        throw fixtureError(path, 'unexpected reference fixture shape');
      }
      reference = file as unknown as ReferenceFixtureFile;
      continue;
    }
    const status = file['expected_status'];
    if (
      (status !== 200 && status !== 422) ||
      typeof file['evaluated_at'] !== 'string' ||
      typeof file['title'] !== 'string' ||
      !('request' in file) ||
      !isRecord(file['expected'])
    ) {
      throw fixtureError(path, 'unexpected evaluation fixture shape');
    }
    evaluations.push({
      id: file['id'],
      title: file['title'],
      evaluated_at: file['evaluated_at'],
      request: file['request'],
      expected_status: status,
      expected: file['expected'],
    });
  }
  if (reference === undefined) throw fixtureError('r01', 'reference fixture R01 not found');
  return { evaluations, reference };
}

/** Structural equality with JSON semantics: key order is ignored, array order is significant. */
export function jsonDeepEqual(a: unknown, b: unknown): boolean {
  if (a === b) return true;
  if (Array.isArray(a) || Array.isArray(b)) {
    return (
      Array.isArray(a) &&
      Array.isArray(b) &&
      a.length === b.length &&
      a.every((item, index) => jsonDeepEqual(item, b[index]))
    );
  }
  if (isRecord(a) && isRecord(b)) {
    const aKeys = Object.keys(a);
    return (
      aKeys.length === Object.keys(b).length &&
      aKeys.every((key) => Object.hasOwn(b, key) && jsonDeepEqual(a[key], b[key]))
    );
  }
  return false;
}

export interface MockEvaluationApiOptions {
  /**
   * The injected evaluation clock. Fixtures E28 and E29 share an identical request and differ only
   * in `evaluated_at`; when several fixtures match, this selects one. Without it, an ambiguous
   * request returns a `mock_error` rather than silently picking a fixture.
   */
  evaluatedAt?: string;
}

const { evaluations: MOCK_EVALUATION_FIXTURES, reference: MOCK_REFERENCE_FIXTURE } = loadFixtures();

/** The loaded fixtures, exposed read-only for tests. */
export const mockEvaluationFixtures: readonly MockEvaluationFixture[] = MOCK_EVALUATION_FIXTURES;

function mockValidationProblem(fixture: MockEvaluationFixture): Problem {
  // 422 fixtures assert only status, code and errors; type/title are filled in and labelled MOCK.
  const expected = fixture.expected as Pick<Problem, 'status' | 'code' | 'errors'>;
  return {
    type: 'about:blank',
    title: `MOCK validation failure (fixture ${fixture.id})`,
    status: expected.status,
    code: expected.code,
    ...(expected.errors === undefined ? {} : { errors: structuredClone(expected.errors) }),
  };
}

export function createMockEvaluationApi(options: MockEvaluationApiOptions = {}): EvaluationApi {
  return {
    evaluate(request: EvaluationRequest): Promise<EvaluateOutcome> {
      // Compare what would go over the wire (JSON.stringify drops undefined members).
      const wireRequest: unknown = JSON.parse(JSON.stringify(request));
      let matches = MOCK_EVALUATION_FIXTURES.filter((fixture) =>
        jsonDeepEqual(fixture.request, wireRequest),
      );
      if (options.evaluatedAt !== undefined) {
        const { evaluatedAt } = options;
        matches = matches.filter((fixture) => fixture.evaluated_at === evaluatedAt);
      }

      const [fixture, ...others] = matches;
      if (fixture === undefined) {
        return Promise.resolve({
          kind: 'mock_error',
          message:
            'MOCK: no contract fixture matches this request. The mock API only replays ' +
            'contracts/fixtures/evaluations; use the real backend for other inputs.',
        });
      }
      if (others.length > 0) {
        return Promise.resolve({
          kind: 'mock_error',
          message:
            `MOCK: fixtures ${matches.map((match) => match.id).join(', ')} share this request; ` +
            'pass the `evaluatedAt` option to choose one.',
        });
      }

      if (fixture.expected_status === 200) {
        return Promise.resolve({
          kind: 'ok',
          origin: 'mock',
          result: structuredClone(fixture.expected) as EvaluationResult,
        });
      }
      const problem = mockValidationProblem(fixture);
      if (!isValidationProblem(problem)) {
        return Promise.resolve({
          kind: 'problem',
          origin: 'mock',
          status: problem.status,
          problem,
        });
      }
      return Promise.resolve({ kind: 'validation_failed', origin: 'mock', problem });
    },

    getReference(): Promise<ReferenceOutcome> {
      // R01 holds a placeholder for `currencies`; the MOCK list is its expected_currencies_subset.
      const data: ReferenceData = {
        ...structuredClone(MOCK_REFERENCE_FIXTURE.expected),
        currencies: structuredClone(MOCK_REFERENCE_FIXTURE.expected_currencies_subset),
      };
      return Promise.resolve({ kind: 'ok', origin: 'mock', data });
    },
  };
}
