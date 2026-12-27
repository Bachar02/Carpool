import type { ReactNode } from 'react';
import { IntlProvider } from 'react-intl';
import { DEFAULT_LOCALE, formattingLocale, getMessages } from './locales';

/** `locale` is a catalogue locale (en, fr, ar); formatting may use a variant of it. */
export function IntlRoot({ locale, children }: { locale: string; children: ReactNode }) {
  return (
    <IntlProvider
      locale={formattingLocale(locale)}
      defaultLocale={DEFAULT_LOCALE}
      messages={getMessages(locale)}
    >
      {children}
    </IntlProvider>
  );
}
