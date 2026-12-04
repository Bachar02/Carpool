// Review Q-89: ICU number/date/time arguments format floats inside the message catalogue, where
// the lint rules cannot see them (e.g. `{v, number}` turns "0.951030" into "0.951"). Business
// numbers must be passed to messages as strings pre-formatted by src/format/.
import { readdirSync, readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import {
  isDateElement,
  isNumberElement,
  isPluralElement,
  isSelectElement,
  isTagElement,
  isTimeElement,
  parse,
  type MessageFormatElement,
} from '@formatjs/icu-messageformat-parser';
import { describe, expect, it } from 'vitest';

/**
 * Arguments allowed to drive `plural`/`selectordinal`: integer COUNTS only (never amounts,
 * quantities, prices or percentages). `#` inside a plural is rendered with number formatting, so
 * a new entry here needs review.
 */
const PLURAL_COUNT_ARGUMENTS: ReadonlySet<string> = new Set([
  'count',
  'item_count',
  'passenger_count',
]);

/** Returns one violation string per forbidden construct in an ICU message. */
export function catalogueViolations(id: string, message: string): string[] {
  const violations: string[] = [];
  const visit = (elements: MessageFormatElement[]): void => {
    for (const element of elements) {
      if (isNumberElement(element)) {
        violations.push(`${id}: {${element.value}, number} rounds; pass a pre-formatted string`);
      } else if (isDateElement(element) || isTimeElement(element)) {
        violations.push(
          `${id}: {${element.value}, date|time} formats in the catalogue; use src/format/`,
        );
      } else if (isPluralElement(element)) {
        if (!PLURAL_COUNT_ARGUMENTS.has(element.value)) {
          const kind = element.pluralType === 'ordinal' ? 'selectordinal' : 'plural';
          violations.push(
            `${id}: ${kind} on "${element.value}", which is not an allowed count argument`,
          );
        }
        Object.values(element.options).forEach((option) => {
          visit(option.value);
        });
      } else if (isSelectElement(element)) {
        Object.values(element.options).forEach((option) => {
          visit(option.value);
        });
      } else if (isTagElement(element)) {
        visit(element.children);
      }
    }
  };
  visit(parse(message));
  return violations;
}

const messagesDir = resolve(process.cwd(), 'src/i18n/messages');
const catalogueFiles = readdirSync(messagesDir).filter((name) => name.endsWith('.json'));

describe('message catalogues (Q-89)', () => {
  it('finds the catalogues', () => {
    expect(catalogueFiles).toContain('en.json');
  });

  it.each(catalogueFiles)('%s parses and passes business values only as strings', (file) => {
    const catalogue = JSON.parse(readFileSync(resolve(messagesDir, file), 'utf8')) as Record<
      string,
      unknown
    >;
    const violations = Object.entries(catalogue).flatMap(([id, message]) => {
      expect(typeof message, id).toBe('string');
      return catalogueViolations(id, String(message));
    });
    expect(violations).toEqual([]);
  });
});

describe('catalogueViolations', () => {
  it.each([
    ['plain number', 'Price: {v, number}'],
    ['number skeleton', 'Price: {v, number, ::currency/EUR}'],
    ['integer style', 'About {v, number, integer} km'],
    ['percent', '{share, number, percent}'],
    ['date', 'Observed {d, date, short}'],
    ['time', 'At {t, time}'],
    ['plural on an amount', '{amount, plural, one {# euro} other {# euros}}'],
    ['selectordinal on a value', '{value, selectordinal, one {#st} other {#th}}'],
    ['number nested in select', '{kind, select, toll {{v, number}} other {x}}'],
    ['number nested in a tag', '<b>{v, number}</b>'],
  ])('rejects %s', (_name, message) => {
    expect(catalogueViolations('sample', message)).not.toEqual([]);
  });

  it.each([
    ['string argument', 'This offer is above the estimated range of {range}.'],
    ['select', '{status, select, compared {Compared} other {Not compared}}'],
    ['plural on a count', '{count, plural, one {# expense} other {# expenses}}'],
    ['tag', 'See <link>assumptions</link> for {low} to {high}.'],
  ])('allows %s', (_name, message) => {
    expect(catalogueViolations('sample', message)).toEqual([]);
  });
});
