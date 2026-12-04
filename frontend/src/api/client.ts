import { isValidationProblem, parseProblem } from './problem';
import type {
  EvaluateOutcome,
  EvaluationApi,
  EvaluationRequest,
  EvaluationResult,
  NetworkFailure,
  ProblemOutcome,
  ReferenceData,
  ReferenceOutcome,
  UnexpectedResponse,
} from './types';

export type {
  ApiOrigin,
  EvaluateOutcome,
  EvaluationApi,
  EvaluationRequest,
  EvaluationResult,
  ReferenceData,
  ReferenceOutcome,
} from './types';

/**
 * Same-origin API prefix (ADR-0007). Never an absolute URL: no CORS exists in any environment.
 * In development the Vite proxy strips `/api` before forwarding to the backend.
 */
export const API_BASE_PATH = '/api';
export const EVALUATIONS_PATH = `${API_BASE_PATH}/v1/evaluations`;
export const REFERENCE_PATH = `${API_BASE_PATH}/v1/reference`;

/** Client-side limit for one request, including reading the body. */
export const DEFAULT_TIMEOUT_MS = 15_000;

export interface HttpEvaluationApiOptions {
  /** Injected for tests; defaults to the global `fetch`. */
  fetchFn?: typeof fetch;
  timeoutMs?: number;
}

type RawResponse = { kind: 'response'; status: number; contentType: string; body: unknown };

const JSON_ACCEPT = 'application/json, application/problem+json';

function mediaType(contentTypeHeader: string | null): string {
  return (contentTypeHeader ?? '').split(';')[0]?.trim().toLowerCase() ?? '';
}

async function sendJson(
  fetchFn: typeof fetch,
  timeoutMs: number,
  path: string,
  init: RequestInit,
): Promise<RawResponse | NetworkFailure | UnexpectedResponse> {
  const controller = new AbortController();
  // Only this timer aborts the controller, so `signal.aborted` means the request timed out.
  const timer = setTimeout(() => {
    controller.abort();
  }, timeoutMs);

  try {
    const response = await fetchFn(path, {
      ...init,
      signal: controller.signal,
      credentials: 'same-origin',
      cache: 'no-store',
    });
    const contentType = mediaType(response.headers.get('Content-Type'));
    if (contentType !== 'application/json' && contentType !== 'application/problem+json') {
      return { kind: 'unexpected_response', status: response.status };
    }
    let body: unknown;
    try {
      body = await response.json();
    } catch (error) {
      if (controller.signal.aborted) return { kind: 'network_error', reason: 'timeout' };
      if (error instanceof SyntaxError) {
        return { kind: 'unexpected_response', status: response.status };
      }
      return { kind: 'network_error', reason: 'network' };
    }
    return { kind: 'response', status: response.status, contentType, body };
  } catch {
    // fetch rejects only for transport failures (offline, DNS, connection reset) or our abort.
    return { kind: 'network_error', reason: controller.signal.aborted ? 'timeout' : 'network' };
  } finally {
    clearTimeout(timer);
  }
}

function asProblemOutcome(raw: RawResponse): ProblemOutcome | UnexpectedResponse {
  const problem = parseProblem(raw.body);
  if (problem !== undefined) {
    return { kind: 'problem', origin: 'http', status: raw.status, problem };
  }
  return { kind: 'unexpected_response', status: raw.status };
}

function isJsonObject(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

/**
 * `fetch` implementation of {@link EvaluationApi}. 200 bodies are trusted to match the contract
 * (the backend is validated against it by contract tests); they are not re-validated here.
 */
export function createHttpEvaluationApi(options: HttpEvaluationApiOptions = {}): EvaluationApi {
  const fetchFn = options.fetchFn ?? ((input, init) => fetch(input, init));
  const timeoutMs = options.timeoutMs ?? DEFAULT_TIMEOUT_MS;

  return {
    async evaluate(request: EvaluationRequest): Promise<EvaluateOutcome> {
      const raw = await sendJson(fetchFn, timeoutMs, EVALUATIONS_PATH, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', Accept: JSON_ACCEPT },
        body: JSON.stringify(request),
      });
      if (raw.kind !== 'response') return raw;

      if (raw.status === 200 && raw.contentType === 'application/json' && isJsonObject(raw.body)) {
        return { kind: 'ok', origin: 'http', result: raw.body as unknown as EvaluationResult };
      }
      const outcome = asProblemOutcome(raw);
      if (
        outcome.kind === 'problem' &&
        raw.status === 422 &&
        isValidationProblem(outcome.problem)
      ) {
        return { kind: 'validation_failed', origin: 'http', problem: outcome.problem };
      }
      return outcome;
    },

    async getReference(): Promise<ReferenceOutcome> {
      const raw = await sendJson(fetchFn, timeoutMs, REFERENCE_PATH, {
        method: 'GET',
        headers: { Accept: JSON_ACCEPT },
      });
      if (raw.kind !== 'response') return raw;

      if (raw.status === 200 && raw.contentType === 'application/json' && isJsonObject(raw.body)) {
        return { kind: 'ok', origin: 'http', data: raw.body as unknown as ReferenceData };
      }
      return asProblemOutcome(raw);
    },
  };
}
