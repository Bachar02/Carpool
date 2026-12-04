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
