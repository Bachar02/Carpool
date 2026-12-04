// Contract types re-exported from the generated OpenAPI schema (src/api/generated/, never hand-edited).
// Components import these aliases instead of reaching into the generated file.
import type { components } from './generated/schema';

type Schemas = components['schemas'];

export type EvaluationRequest = Schemas['EvaluationRequest'];
export type EvaluationResult = Schemas['EvaluationResult'];
export type ReferenceData = Schemas['ReferenceData'];
export type Problem = Schemas['Problem'];
export type ProblemCode = Problem['code'];
export type FieldError = NonNullable<Problem['errors']>[number];
export type Money = Schemas['Money'];
export type SignedMoney = Schemas['SignedMoney'];

/** A 422 `validation_failed` problem; `errors` is always present for this code. */
export type ValidationProblem = Problem & {
  code: 'validation_failed';
  errors: FieldError[];
};

/** Which implementation produced an outcome. `mock` outcomes come from synthetic fixtures. */
export type ApiOrigin = 'http' | 'mock';

/** Transport-level failures: no usable HTTP response was received. */
export type NetworkFailure = { kind: 'network_error'; reason: 'timeout' | 'network' };

/** An HTTP response that is neither a contract result nor a problem+json body (e.g. a proxy 502). */
export type UnexpectedResponse = { kind: 'unexpected_response'; status: number };

/** Only the mock API produces this: the request has no matching contract fixture. Never shown as a real error. */
export type MockFailure = { kind: 'mock_error'; message: string };

export type ProblemOutcome = {
  kind: 'problem';
  origin: ApiOrigin;
  status: number;
  problem: Problem;
};

export type EvaluateOutcome =
  | { kind: 'ok'; origin: ApiOrigin; result: EvaluationResult }
  | { kind: 'validation_failed'; origin: ApiOrigin; problem: ValidationProblem }
  | ProblemOutcome
  | NetworkFailure
  | UnexpectedResponse
  | MockFailure;

export type ReferenceOutcome =
  | { kind: 'ok'; origin: ApiOrigin; data: ReferenceData }
  | ProblemOutcome
  | NetworkFailure
  | UnexpectedResponse
  | MockFailure;

/**
 * The single boundary between the UI and the backend. The backend is authoritative for every
 * calculation; implementations only transport and classify responses.
 */
export interface EvaluationApi {
  evaluate(request: EvaluationRequest): Promise<EvaluateOutcome>;
  getReference(): Promise<ReferenceOutcome>;
}
