// Contract types re-exported from the generated OpenAPI schema (src/api/generated/, never hand-edited).
// Components import these aliases instead of reaching into the generated file.
import type { components } from './generated/schema';

type Schemas = components['schemas'];

export type EvaluationRequest = Schemas['EvaluationRequest'];
export type EvaluationResult = Schemas['EvaluationResult'];
export type ReferenceData = Schemas['ReferenceData'];
export type Money = Schemas['Money'];
export type SignedMoney = Schemas['SignedMoney'];
export type DistanceUnit = Schemas['DistanceUnit'];
export type ConsumptionUnit = Schemas['ConsumptionUnit'];
export type EnergyUnit = Schemas['EnergyUnit'];
export type EnergyType = Schemas['EnergyType'];
export type ConsumptionBasis = Schemas['ConsumptionBasis'];
export type CostSharingMethod = Schemas['CostSharingMethod'];
export type ExpenseKind = Schemas['ExpenseKind'];
export type OfficialRating = Schemas['OfficialRating'];
export type OfficialCycle = OfficialRating['cycle'];
export type SpeedProfile = Schemas['SpeedProfile'];
export type SourceKind = Schemas['Source']['kind'];
export type ExpenseInput = Schemas['ExpenseInput'];
export type PresentedRange = Schemas['PresentedRange'];
export type Comparison = Schemas['Comparison'];
export type ComparisonPosition = NonNullable<Comparison['position']>;
export type Confidence = Schemas['Confidence'];
export type ConfidenceLevel = Confidence['level'];
export type ConfidenceFactor = Confidence['factors'][number];
export type AssumptionNote = Schemas['AssumptionNote'];
export type LimitationNote = Schemas['LimitationNote'];
export type WarningNote = Schemas['WarningNote'];
export type AssumptionCode = AssumptionNote['code'];
export type LimitationCode = LimitationNote['code'];
export type WarningCode = WarningNote['code'];
export type CalculationStep = EvaluationResult['calculation']['steps'][number];
export type FormulaId = CalculationStep['formula_id'];

/** The problem body exactly as the contract (openapi.yaml) defines it. */
/** Drawing positions for the price comparison (calculation-spec §10.4). */
export type PriceScale = NonNullable<EvaluationResult['comparison']['scale']>;
export type ContractProblem = Schemas['Problem'];
export type ProblemCode = ContractProblem['code'];
export type KnownFieldError = NonNullable<ContractProblem['errors']>[number];
export type FieldErrorCode = KnownFieldError['code'];

/**
 * A field error whose code this client does not know (e.g. added by a newer backend, review Q-92).
 * It is kept so the UI can still show a generic message on that field. `received_code` is present
 * only when the code is a plain snake_case token (never arbitrary text).
 */
export type UnrecognizedFieldError = {
  pointer: string;
  code: 'unrecognized';
  received_code?: string;
};
export type FieldError = KnownFieldError | UnrecognizedFieldError;

/**
 * Problem as seen by the client: the contract shape, except that unknown problem or field-error
 * codes are preserved as `'unrecognized'` instead of rejecting the whole body (forward compatible
 * with additive contract changes).
 */
export type Problem = Omit<ContractProblem, 'code' | 'errors'> & {
  code: ProblemCode | 'unrecognized';
  received_code?: string;
  errors?: FieldError[];
};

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
