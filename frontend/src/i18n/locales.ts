import ar from './messages/ar.json';
import en from './messages/en.json';
import fr from './messages/fr.json';

/** ICU message catalogue: message id -> ICU MessageFormat string. */
export type MessageCatalogue = Record<string, string>;

/** Source catalogue. Every other locale must provide the same ids (missing ids fall back to en). */
export const DEFAULT_LOCALE = 'en';

/**
 * Available catalogues. Add a locale by adding src/i18n/messages/<locale>.json and registering it
 * here; right-to-left locales need no extra work (direction comes from the locale's script).
 */
const CATALOGUES: Readonly<Record<string, MessageCatalogue>> = { en, fr, ar };

/** Each language's name in itself, for the language switcher (never translated). */
export const LOCALE_NAMES: Readonly<Record<string, string>> = {
  en: 'English',
  fr: 'Français',
  ar: 'العربية',
};

/**
 * The locale used for number, date and unit formatting. Arabic uses Western digits (0-9), as is
 * usual in the Maghreb, the first Arabic-speaking market (M4a decision, 2026-12-09).
 */
const FORMATTING_LOCALES: Readonly<Record<string, string>> = { ar: 'ar-u-nu-latn' };

export function formattingLocale(locale: string): string {
  return FORMATTING_LOCALES[locale] ?? locale;
}

export const SUPPORTED_LOCALES: readonly string[] = Object.keys(CATALOGUES);

// Unicode script codes written right to left (CLDR), checked on the locale's likely script.
const RTL_SCRIPTS: ReadonlySet<string> = new Set([
  'Adlm',
  'Arab',
  'Hebr',
  'Mand',
  'Mend',
  'Nkoo',
  'Rohg',
  'Samr',
  'Syrc',
  'Thaa',
  'Yezi',
]);

export type TextDirection = 'ltr' | 'rtl';

export function getTextDirection(locale: string): TextDirection {
  try {
    const script = new Intl.Locale(locale).maximize().script;
    return script !== undefined && RTL_SCRIPTS.has(script) ? 'rtl' : 'ltr';
  } catch {
    return 'ltr';
  }
}

/**
 * Picks the first supported locale from the user's preferences (exact tag, then base language),
 * falling back to {@link DEFAULT_LOCALE}.
 */
export function resolveLocale(preferred: readonly string[]): string {
  for (const tag of preferred) {
    if (SUPPORTED_LOCALES.includes(tag)) return tag;
    try {
      const { language } = new Intl.Locale(tag);
      if (SUPPORTED_LOCALES.includes(language)) return language;
    } catch {
      // Ignore malformed tags from the environment.
    }
  }
  return DEFAULT_LOCALE;
}

export function getMessages(locale: string): MessageCatalogue {
  return CATALOGUES[locale] ?? en;
}
