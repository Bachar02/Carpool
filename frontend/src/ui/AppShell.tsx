import type { ReactNode } from 'react';
import { FormattedMessage } from 'react-intl';
import { LanguageSwitcher } from './LanguageSwitcher';

/** The product mark, a price against its range (decorative; the product name is always written next to it). */
export function BrandMark() {
  return (
    <svg className="brand__mark" viewBox="0 0 32 32" aria-hidden="true" focusable="false">
      <rect width="32" height="32" rx="7" className="brand__mark-bg" />
      <path d="M6 16h13" className="brand__mark-line" />
      <path d="M24 8v16" className="brand__mark-offer" />
    </svg>
  );
}

export interface AppShellProps {
  /** From the reference data, when available. */
  versions?: { methodology: string; contract: string } | undefined;
  children: ReactNode;
}

export function AppShell({ versions, children }: AppShellProps) {
  return (
    <div className="app">
      <header className="site-header">
        <div className="site-header__inner">
          <p className="brand">
            <BrandMark />
            <span className="brand__name">
              <FormattedMessage id="app.title" />
            </span>
            <span className="tag">
              <FormattedMessage id="app.previewBadge" />
            </span>
          </p>
          <LanguageSwitcher />
        </div>
      </header>
      <main className="site-main" id="main">
        {children}
      </main>
      <footer className="site-footer">
        <div className="site-footer__inner">
          <p>
            <FormattedMessage id="app.footer.disclaimer" />
          </p>
          <p>
            <FormattedMessage id="app.footer.privacy" />
          </p>
          <p className="site-footer__meta">
            {versions === undefined ? null : (
              <span>
                <FormattedMessage
                  id="app.footer.versions"
                  values={{
                    methodology: <bdi>{versions.methodology}</bdi>,
                    contract: <bdi>{versions.contract}</bdi>,
                  }}
                />
              </span>
            )}
            <span>
              <FormattedMessage id="app.workingName" />
            </span>
          </p>
        </div>
      </footer>
    </div>
  );
}
