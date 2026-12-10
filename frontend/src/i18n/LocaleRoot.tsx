import { createContext, useContext, useEffect, useMemo, useState, type ReactNode } from 'react';
import { IntlRoot } from './IntlRoot';
import { DEFAULT_LOCALE, getMessages, getTextDirection } from './locales';

export interface LocaleSwitch {
  locale: string;
  setLocale: (locale: string) => void;
}

const LocaleContext = createContext<LocaleSwitch>({
  locale: DEFAULT_LOCALE,
  setLocale: () => undefined,
});

/** The current catalogue locale and a way to change it (the language switcher). */
export function useLocaleSwitch(): LocaleSwitch {
  return useContext(LocaleContext);
}

/**
 * Holds the chosen language. Switching re-renders the app with the new messages and formatting;
 * application state (the journey, the form, results) is kept. The document's `lang`, `dir` and
 * title follow the language.
 */
export function LocaleRoot({
  initial,
  onChange,
  children,
}: {
  initial: string;
  /** Called after an explicit switch, to remember the choice. */
  onChange?: ((locale: string) => void) | undefined;
  children: ReactNode;
}) {
  const [locale, setLocaleState] = useState(initial);

  useEffect(() => {
    const root = document.documentElement;
    root.lang = locale;
    root.dir = getTextDirection(locale);
    document.title = getMessages(locale)['app.title'] ?? document.title;
  }, [locale]);

  const value = useMemo<LocaleSwitch>(
    () => ({
      locale,
      setLocale: (next) => {
        setLocaleState(next);
        onChange?.(next);
      },
    }),
    [locale, onChange],
  );

  return (
    <LocaleContext.Provider value={value}>
      <IntlRoot locale={locale}>{children}</IntlRoot>
    </LocaleContext.Provider>
  );
}
