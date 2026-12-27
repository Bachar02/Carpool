import { describe, expect, it } from 'vitest';
import en from './messages/en.json';
import {
  DEFAULT_LOCALE,
  formattingLocale,
  getMessages,
  getTextDirection,
  resolveLocale,
} from './locales';

describe('locales', () => {
  it('derives text direction from the locale script', () => {
    expect(getTextDirection('en')).toBe('ltr');
    expect(getTextDirection('ja-JP')).toBe('ltr');
    for (const rtl of ['ar', 'ar-EG', 'he', 'he-IL', 'fa', 'ur', 'ckb']) {
      expect(getTextDirection(rtl), rtl).toBe('rtl');
    }
    expect(getTextDirection('not a locale')).toBe('ltr');
  });

  it('resolves the first supported preference and falls back to en', () => {
    expect(resolveLocale(['en-GB', 'fr'])).toBe('en');
    expect(resolveLocale(['fr-FR', 'de'])).toBe('fr');
    expect(resolveLocale(['ar-TN'])).toBe('ar');
    expect(resolveLocale(['de-DE', 'it'])).toBe(DEFAULT_LOCALE);
    expect(resolveLocale(['%%invalid', 'en'])).toBe('en');
    expect(resolveLocale([])).toBe('en');
  });

  it('formats Arabic with Western digits', () => {
    expect(formattingLocale('ar')).toBe('ar-u-nu-latn');
    expect(new Intl.Locale(formattingLocale('ar')).numberingSystem).toBe('latn');
    expect(formattingLocale('fr')).toBe('fr');
  });

  it('serves the en catalogue', () => {
    expect(getMessages('en')).toBe(en);
    expect(getMessages('xx')).toBe(en);
  });
});
