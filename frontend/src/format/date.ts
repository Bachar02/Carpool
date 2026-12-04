/**
 * Locale display of backend dates. Presentation only: no date arithmetic, no clock, no limits.
 * Dates are shown in UTC because the backend defines them in UTC (calculation-spec §11.1). Any
 * value that is not the exact contract format, or that does not round-trip, is returned as-is.
 */

const DATE_ONLY = /^\d{4}-\d{2}-\d{2}$/;
/** RFC 3339 UTC, whole seconds, 'Z' suffix (EvaluationResult.evaluated_at). */
const UTC_TIMESTAMP = /^(\d{4}-\d{2}-\d{2})T(\d{2}:\d{2}:\d{2})Z$/;

function format(date: Date, locale: string, options: Intl.DateTimeFormatOptions): string {
  return new Intl.DateTimeFormat(locale, { ...options, timeZone: 'UTC' }).format(date);
}

/** Formats a contract `date` (YYYY-MM-DD), e.g. `observed_on`, as a localized calendar date. */
export function formatDateOnly(value: string, locale: string): string {
  if (!DATE_ONLY.test(value)) return value;
  try {
    const date = new Date(`${value}T00:00:00Z`);
    if (date.toISOString().slice(0, 10) !== value) return value;
    return format(date, locale, { year: 'numeric', month: 'long', day: 'numeric' });
  } catch {
    return value;
  }
}

/** Formats `evaluated_at` (e.g. 2026-12-03T12:00:00Z) as a localized UTC date and time. */
export function formatUtcTimestamp(value: string, locale: string): string {
  const match = UTC_TIMESTAMP.exec(value);
  if (match === null) return value;
  try {
    const date = new Date(value);
    if (date.toISOString() !== `${match[1] ?? ''}T${match[2] ?? ''}.000Z`) return value;
    return format(date, locale, {
      year: 'numeric',
      month: 'long',
      day: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
      timeZoneName: 'short',
    });
  } catch {
    return value;
  }
}
