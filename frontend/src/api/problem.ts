import type { FieldError, FieldErrorCode, Problem, ProblemCode, ValidationProblem } from './types';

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

const FIELD_ERROR_CODES: Readonly<Record<FieldErrorCode, true>> = {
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

/** Unknown codes are echoed only if they look like contract codes (no free text). */
const SAFE_CODE_PATTERN = /^[a-z][a-z0-9_]{0,63}$/;

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

function isKeyOf<T extends string>(set: Readonly<Record<T, true>>, value: string): value is T {
  return Object.hasOwn(set, value);
}

function receivedCode(code: string): { received_code: string } | Record<string, never> {
  return SAFE_CODE_PATTERN.test(code) ? { received_code: code } : {};
}

/** Keeps `params` only if it is an object of strings, as the contract defines it. */
function stringParams(value: unknown): Record<string, string> | undefined {
  if (!isRecord(value)) return undefined;
  const entries = Object.entries(value);
  if (!entries.every(([, param]) => typeof param === 'string')) return undefined;
  return Object.fromEntries(entries) as Record<string, string>;
}

function parseFieldError(value: unknown): FieldError | undefined {
  if (!isRecord(value)) return undefined;
  const { pointer, code } = value;
  if (typeof pointer !== 'string' || typeof code !== 'string') return undefined;
  if (!isKeyOf(FIELD_ERROR_CODES, code)) {
    return { pointer, code: 'unrecognized', ...receivedCode(code) };
  }
  const params = stringParams(value['params']);
  return { pointer, code, ...(params === undefined ? {} : { params }) };
}

/**
 * Parses an RFC 9457 problem body. Returns undefined if the required members are missing or
 * mistyped (then it is not a contract problem). Unknown problem or field-error codes are kept as
 * `'unrecognized'` so that known field errors are never lost (review Q-92).
 */
export function parseProblem(value: unknown): Problem | undefined {
  if (!isRecord(value)) return undefined;
  const { type, title, status, code, detail, errors } = value;
  if (
    typeof type !== 'string' ||
    typeof title !== 'string' ||
    typeof status !== 'number' ||
    typeof code !== 'string'
  ) {
    return undefined;
  }

  let fieldErrors: FieldError[] | undefined;
  if (errors !== undefined) {
    if (!Array.isArray(errors)) return undefined;
    const parsed = errors.map(parseFieldError);
    if (parsed.some((error) => error === undefined)) return undefined;
    fieldErrors = parsed as FieldError[];
  }

  return {
    type,
    title,
    status,
    ...(isKeyOf(PROBLEM_CODES, code)
      ? { code }
      : { code: 'unrecognized' as const, ...receivedCode(code) }),
    ...(typeof detail === 'string' ? { detail } : {}),
    ...(fieldErrors === undefined ? {} : { errors: fieldErrors }),
  };
}

export function isValidationProblem(problem: Problem): problem is ValidationProblem {
  return problem.code === 'validation_failed' && Array.isArray(problem.errors);
}
