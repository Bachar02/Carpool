import type { FieldError, Problem, ProblemCode, ValidationProblem } from './types';

// Record<Code, true> forces these sets to list exactly the generated enum values: regenerating
// the schema with an added or removed code makes typecheck fail until the set is updated.
const PROBLEM_CODES: Readonly<Record<ProblemCode, true>> = {
  malformed_request: true,
  payload_too_large: true,
  unsupported_media_type: true,
  validation_failed: true,
  rate_limited: true,
  not_found: true,
  method_not_allowed: true,
  internal_error: true,
};

const FIELD_ERROR_CODES: Readonly<Record<FieldError['code'], true>> = {
  required: true,
  unknown_field: true,
  invalid_type: true,
  invalid_decimal: true,
  value_out_of_range: true,
  too_many_decimal_places: true,
  too_many_items: true,
  unknown_currency: true,
  currency_mismatch: true,
  unit_incompatible_with_energy_type: true,
  unsupported_value: true,
  date_in_future: true,
};

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

function isKeyOf<T extends string>(set: Readonly<Record<T, true>>, value: unknown): value is T {
  return typeof value === 'string' && Object.hasOwn(set, value);
}

function isFieldError(value: unknown): value is FieldError {
  return (
    isRecord(value) &&
    typeof value['pointer'] === 'string' &&
    isKeyOf(FIELD_ERROR_CODES, value['code'])
  );
}

/** Structural check of an RFC 9457 problem body against the contract's required fields. */
export function isProblem(value: unknown): value is Problem {
  if (!isRecord(value)) return false;
  const errors = value['errors'];
  return (
    typeof value['type'] === 'string' &&
    typeof value['title'] === 'string' &&
    typeof value['status'] === 'number' &&
    isKeyOf(PROBLEM_CODES, value['code']) &&
    (errors === undefined || (Array.isArray(errors) && errors.every(isFieldError)))
  );
}

export function isValidationProblem(problem: Problem): problem is ValidationProblem {
  return problem.code === 'validation_failed' && Array.isArray(problem.errors);
}
