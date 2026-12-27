import { SUPPORTED_LOCALES, resolveLocale } from './locales';

/** Local storage key for the chosen language: a UI preference, nothing else is stored. */
export const LOCALE_STORAGE_KEY = 'carpool.locale';
/** `?lang=fr` opens the page in a given language (links, screenshots). */
export const LOCALE_PARAM = 'lang';

function storedLocale(storage: Pick<Storage, 'getItem'> | null): string | null {
  try {
    return storage?.getItem(LOCALE_STORAGE_KEY) ?? null;
  } catch {
    return null; // storage disabled or blocked
  }
}

/** The page's language: the URL parameter, then the saved choice, then the browser languages. */
export function initialLocale(
  search: string,
  storage: Pick<Storage, 'getItem'> | null,
  languages: readonly string[],
): string {
  const requested = new URLSearchParams(search).get(LOCALE_PARAM);
  for (const candidate of [requested, storedLocale(storage)]) {
    if (candidate !== null && SUPPORTED_LOCALES.includes(candidate)) return candidate;
  }
  return resolveLocale(languages);
}

/**
 * Remembers an explicit choice. A `lang` parameter already in the URL is updated so that a reload
 * keeps the chosen language; none is added otherwise.
 */
export function rememberLocale(
  locale: string,
  storage: Pick<Storage, 'setItem'> | null,
  location: { href: string },
  replaceUrl: (url: string) => void,
): void {
  try {
    storage?.setItem(LOCALE_STORAGE_KEY, locale);
  } catch {
    // The choice then lasts for this page only.
  }
  const url = new URL(location.href);
  if (url.searchParams.has(LOCALE_PARAM)) {
    url.searchParams.set(LOCALE_PARAM, locale);
    replaceUrl(url.toString());
  }
}
