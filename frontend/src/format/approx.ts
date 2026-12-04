/**
 * PRESENTATION-ONLY approximations for route facts (duration, distance, elevation, road shares).
 * Their outputs are display text or drawing coordinates; they are NEVER used as, or to derive, a
 * calculation input. The distance sent to the evaluation is the route's own string, unchanged.
 */

const DECIMAL = /^(0|[1-9][0-9]*)(\.[0-9]+)?$/;

function unitText(
  value: number | string,
  locale: string,
  unit: string,
  maximumFractionDigits = 0,
): string {
  return new Intl.NumberFormat(locale, {
    style: 'unit',
    unit,
    unitDisplay: 'short',
    maximumFractionDigits,
  }).format(value as Intl.StringNumericLiteral);
}

/** Whole seconds as "3 hr 25 min" (rounded to the nearest minute). */
export function formatDuration(seconds: number, locale: string): string {
  const totalMinutes = Math.round(seconds / 60);
  const hours = Math.floor(totalMinutes / 60);
  const minutes = totalMinutes % 60;
  if (hours === 0) return unitText(minutes, locale, 'minute');
  if (minutes === 0) return unitText(hours, locale, 'hour');
  return `${unitText(hours, locale, 'hour')} ${unitText(minutes, locale, 'minute')}`;
}

/** A kilometre string rounded for reading: whole km, or one decimal below 10 km. */
export function formatApproxKm(value: string, locale: string): string {
  const match = DECIMAL.exec(value);
  if (match === null) return value;
  return unitText(value, locale, 'kilometer', match[1]?.length === 1 ? 1 : 0);
}

export function formatApproxMetres(value: string, locale: string): string {
  return DECIMAL.test(value) ? unitText(value, locale, 'meter') : value;
}

export function formatApproxPercent(value: string, locale: string): string {
  return DECIMAL.test(value) ? unitText(value, locale, 'percent') : value;
}

export interface BarSegment {
  x: string;
  width: string;
}

/** Positions on a 0-100 drawing axis for a stacked share bar (SVG attributes only). */
export function barSegments(shares: readonly string[]): BarSegment[] {
  let offset = 0;
  return shares.map((share) => {
    const width = DECIMAL.test(share) ? Number(share) : 0;
    const segment = { x: String(offset), width: String(width) };
    offset += width;
    return segment;
  });
}
