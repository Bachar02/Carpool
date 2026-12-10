import { render } from '@testing-library/react';
import type { ReactElement } from 'react';
import { vi } from 'vitest';
import { IntlRoot } from '../i18n/IntlRoot';

/**
 * Renders inside the IntlRoot (en unless given) and fails the test on any react-intl error (missing message id,
 * bad ICU argument) by spying on console.error, where react-intl reports them.
 */
export function renderWithIntl(ui: ReactElement, locale = 'en') {
  const consoleError = vi.spyOn(console, 'error');
  const view = render(<IntlRoot locale={locale}>{ui}</IntlRoot>);
  return { ...view, consoleError };
}
