/**
 * Locale formatting of backend decimal strings. This directory is the ONLY place allowed to use
 * Intl.NumberFormat (see the no-client-arithmetic lint rules and README).
 *
 * Guarantees:
 * - Never rounds or recomputes: the fraction digit count is fixed to the string's own decimal count
 *   (min = max), and the string is passed to Intl as a string (ES2023 Intl.NumberFormat v3 formats
 *   decimal strings exactly, without converting to a binary float).
 * - Exactness is VERIFIED, not assumed: the localized digits are mapped back to ASCII and must equal
 *   the input. If they do not (e.g. an older engine converted a long value such as
 *   "123456789012.345678" to a float), the backend string itself is returned unlocalized.
 * - Never outputs negative zero: "-0", "-0.00" are formatted as "0", "0.00".
 * - Anything that is not a contract decimal string is returned as-is (never parsed).
 */

/** Contract DecimalString / SignedDecimalString (openapi.yaml), full-string match. */
const DECIMAL_PATTERN = /^-?(?:0|[1-9][0-9]{0,11})(?:\.([0-9]{1,6}))?$/;
const NEGATIVE_ZERO_PATTERN = /^-0(?:\.0+)?$/;
const ASCII_DIGITS = '0123456789';

/** The subset of Intl.NumberFormat used here; injectable so tests can simulate older engines. */
export interface ExactNumberFormatter {
  formatToParts(value: Intl.StringNumericLiteral | number): Intl.NumberFormatPart[];
}
export type NumberFormatterFactory = (
  locale: string,
  options: Intl.NumberFormatOptions,
) => ExactNumberFormatter;

const intlFactory: NumberFormatterFactory = (locale, options) =>
  new Intl.NumberFormat(locale, options);

function removeNegativeZeroSign(value: string): string {
  return NEGATIVE_ZERO_PATTERN.test(value) ? value.slice(1) : value;
}

/** Maps each localized digit used by `formatter` back to its ASCII digit. */
function localizedDigitMap(formatter: ExactNumberFormatter): Map<string, string> {
  const map = new Map<string, string>();
  for (const asciiDigit of ASCII_DIGITS) {
    const integerPart = formatter
      .formatToParts(asciiDigit as Intl.StringNumericLiteral)
      .find((part) => part.type === 'integer');
    if (integerPart !== undefined) map.set(integerPart.value, asciiDigit);
  }
  return map;
}

/** Rebuilds the plain ASCII decimal from formatted parts, or undefined if it cannot. */
function toPlainDecimal(
  parts: Intl.NumberFormatPart[],
  digits: Map<string, string>,
): string | undefined {
  let plain = '';
  for (const part of parts) {
    switch (part.type) {
      case 'minusSign':
        plain += '-';
        break;
      case 'decimal':
        plain += '.';
        break;
      case 'integer':
      case 'fraction':
        for (const char of part.value) {
          const ascii = digits.get(char);
          if (ascii === undefined) return undefined;
          plain += ascii;
        }
        break;
      case 'group':
      case 'currency':
      case 'literal':
        break;
      default:
        // Anything else (exponent, compact, plusSign, nan, infinity...) is never expected.
        return undefined;
    }
  }
  return plain;
}

function formatExactly(
  value: string,
  locale: string,
  options: Intl.NumberFormatOptions,
  factory: NumberFormatterFactory,
): string | undefined {
  const match = DECIMAL_PATTERN.exec(value);
  if (match === null) return undefined;
  const fractionDigits = match[1]?.length ?? 0;
  try {
    const formatter = factory(locale, {
      ...options,
      minimumFractionDigits: fractionDigits,
      maximumFractionDigits: fractionDigits,
      notation: 'standard',
    });
    const parts = formatter.formatToParts(value as Intl.StringNumericLiteral);
    const plain = toPlainDecimal(parts, localizedDigitMap(formatter));
    return plain === value ? parts.map((part) => part.value).join('') : undefined;
  } catch {
    // Unsupported locale/currency in this engine: fall back to the exact backend string.
    return undefined;
  }
}

/**
 * Formats a backend decimal string (quantity, percentage, count) for `locale`, preserving every
 * digit. Falls back to the backend string when exact localization cannot be guaranteed.
 */
export function formatDecimal(
  value: string,
  locale: string,
  factory: NumberFormatterFactory = intlFactory,
): string {
  const canonical = removeNegativeZeroSign(value);
  return formatExactly(canonical, locale, { style: 'decimal' }, factory) ?? canonical;
}

/**
 * Formats a backend money object with its own currency, preserving every digit (including
 * trailing zeros and more decimals than the currency's minor units, e.g. canonical unit prices).
 * Falls back to "<amount> <currency>" when exact localization cannot be guaranteed.
 */
export function formatMoney(
  money: { amount: string; currency: string },
  locale: string,
  factory: NumberFormatterFactory = intlFactory,
): string {
  const amount = removeNegativeZeroSign(money.amount);
  return (
    formatExactly(amount, locale, { style: 'currency', currency: money.currency }, factory) ??
    `${amount} ${money.currency}`
  );
}
