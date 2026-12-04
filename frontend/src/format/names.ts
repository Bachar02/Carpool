/**
 * Localized display names (presentation only). Returns undefined when the engine has no name, so
 * callers can show the code alone.
 */
export function createCurrencyNamer(locale: string): (code: string) => string | undefined {
  let names: Intl.DisplayNames | undefined;
  try {
    names = new Intl.DisplayNames([locale], { type: 'currency', fallback: 'none' });
  } catch {
    names = undefined;
  }
  return (code) => {
    try {
      const name = names?.of(code);
      return name === undefined || name === code ? undefined : name;
    } catch {
      return undefined;
    }
  };
}

/** Localized country name for a two-letter code (any case), or undefined. */
export function createRegionNamer(locale: string): (code: string) => string | undefined {
  let names: Intl.DisplayNames | undefined;
  try {
    names = new Intl.DisplayNames([locale], { type: 'region', fallback: 'none' });
  } catch {
    names = undefined;
  }
  return (code) => {
    try {
      return names?.of(code.toUpperCase());
    } catch {
      return undefined;
    }
  };
}
