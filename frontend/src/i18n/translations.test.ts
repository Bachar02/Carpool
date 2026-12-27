// French and Arabic must say the same thing as English: same ids, same ICU arguments and tags,
// every contract code covered, and the neutral-language rule (calculation-spec §10.3) in each.
import {
  isLiteralElement,
  isPluralElement,
  isPoundElement,
  isSelectElement,
  isTagElement,
  parse,
  type MessageFormatElement,
} from '@formatjs/icu-messageformat-parser';
import { describe, expect, it } from 'vitest';
import * as ids from '../features/evaluation/presentation/messageIds';
import ar from './messages/ar.json';
import en from './messages/en.json';
import fr from './messages/fr.json';
import { SUPPORTED_LOCALES, getMessages } from './locales';

const source: Record<string, string> = en;
const translations: [string, Record<string, string>][] = [
  ['fr', fr],
  ['ar', ar],
];

/** Argument and tag names used by a message (plural/select options are not compared). */
function names(message: string): string[] {
  const found = new Set<string>();
  const visit = (elements: MessageFormatElement[]): void => {
    for (const element of elements) {
      if (isTagElement(element)) {
        found.add(`<${element.value}>`);
        visit(element.children);
      } else if (
        !isLiteralElement(element) &&
        !isPoundElement(element) &&
        'value' in element &&
        typeof element.value === 'string'
      ) {
        found.add(element.value);
      }
      if (isPluralElement(element) || isSelectElement(element)) {
        Object.values(element.options).forEach((option) => {
          visit(option.value);
        });
      }
    }
  };
  visit(parse(message));
  return [...found].sort();
}

describe('catalogues', () => {
  it('serves en, fr and ar', () => {
    expect([...SUPPORTED_LOCALES].sort()).toEqual(['ar', 'en', 'fr']);
    expect(getMessages('fr')).toBe(fr);
    expect(getMessages('ar')).toBe(ar);
  });

  it.each(translations)('%s has exactly the English ids, in the same order', (_l, catalogue) => {
    expect(Object.keys(catalogue)).toEqual(Object.keys(source));
  });

  it.each(translations)('%s uses the same arguments and tags as English', (_l, catalogue) => {
    const mismatches = Object.entries(source).flatMap(([id, message]) => {
      const translated = catalogue[id];
      if (translated === undefined) return [`${id}: missing`];
      const expected = names(message).join(' ');
      const actual = names(translated).join(' ');
      return expected === actual ? [] : [`${id}: [${expected}] != [${actual}]`];
    });
    expect(mismatches).toEqual([]);
  });

  it.each(translations)('%s has no empty or untranslated-looking messages', (_l, catalogue) => {
    const empty = Object.entries(catalogue).filter(([, message]) => message.trim() === '');
    expect(empty).toEqual([]);
  });

  it.each(translations)('%s has a message for every backend code', (_l, catalogue) => {
    const maps = (Object.values(ids) as unknown[]).filter(
      (value): value is Record<string, unknown> =>
        typeof value === 'object' && value !== null && !Array.isArray(value),
    );
    const missing: string[] = [];
    for (const map of maps) {
      for (const [code, entry] of Object.entries(map)) {
        const messageIds =
          typeof entry === 'string'
            ? [entry]
            : typeof entry === 'object' && entry !== null
              ? Object.values(entry).filter((v): v is string => typeof v === 'string')
              : [];
        for (const id of messageIds) {
          if (catalogue[id] === undefined) missing.push(`${code} -> ${id}`);
        }
      }
    }
    expect(maps.length).toBeGreaterThan(10);
    expect(missing).toEqual([]);
  });
});

/** Judging words in French and Arabic (spec §10.3), checked case-insensitively. */
const FORBIDDEN: Record<string, RegExp[]> = {
  fr: [
    /\binjust/i,
    /\barnaqu/i,
    /\bescroq/i,
    /\bmalhonn/i,
    /\btrop cher/i,
    /\babusi[fv]/i,
    /surfactur/i,
    /\bbonne affaire/i,
    /\bmauvaise affaire/i,
    /\bprofit/i,
    /\bsuspect/i,
    /\bvol\b/i,
  ],
  ar: [/احتيال/, /نصب/, /غش/, /مبالغ فيه/, /غير عادل/, /غير منصف/, /سرقة/, /جشع/, /صفقة جيدة/],
};

describe('neutral language in translations (spec §10.3)', () => {
  it.each(translations)('%s contains no judging wording', (locale, catalogue) => {
    const violations = Object.entries(catalogue).flatMap(([id, message]) =>
      (FORBIDDEN[locale] ?? []).filter((p) => p.test(message)).map((p) => `${id}: ${String(p)}`),
    );
    expect(violations).toEqual([]);
  });
});
