import type { ReactNode } from 'react';
import { FormattedMessage } from 'react-intl';
import { LanguageSwitcher } from './LanguageSwitcher';

/** The product mark (decorative; the product name is always written next to it). */
export function BrandMark() {
  return (
    <svg className="brand__mark" viewBox="0 0 32 32" aria-hidden="true" focusable="false">
      <rect width="32" height="32" rx="9" className="brand__mark-bg" />
      <path
        d="M8 21.5 C 11 21.5, 12 10.5, 16 10.5 S 21 21.5, 24 21.5"
        className="brand__mark-line"
      />
      <circle cx="8" cy="21.5" r="2.25" className="brand__mark-dot" />
      <circle cx="24" cy="21.5" r="2.25" className="brand__mark-dot" />
      <circle cx="16" cy="10.5" r="2.25" className="brand__mark-dot" />
    </svg>
  );
}

export interface AppShellProps {
  /** From the reference data, when available. */
  versions: { methodology: string; contract: string } | undefined;
  /** The journey search: the centrepiece of the landing. */
  search: ReactNode;
  /** True once a journey has been started; the hero then makes room. */
  started: boolean;
  children: ReactNode;
}

export function AppShell({ versions, search, started, children }: AppShellProps) {
  return (
    <div className="app">
      <header className="site-header">
        <div className="site-header__inner">
          <p className="brand">
            <BrandMark />
            <span className="brand__name">
              <FormattedMessage id="app.title" />
            </span>
            <span className="badge badge--onhero">
              <FormattedMessage id="app.previewBadge" />
            </span>
          </p>
          <LanguageSwitcher />
        </div>
      </header>
      <main className="site-main" id="main">
        <div className={`hero${started ? ' hero--compact' : ''}`}>
          <div className="hero__inner">
            <h1 className="hero__title">
              <FormattedMessage id="app.tagline" />
            </h1>
            <p className="hero__lead">
              <FormattedMessage id="app.description" />
            </p>
            {search}
          </div>
        </div>
        <div className="flow">{children}</div>
      </main>
      <footer className="site-footer">
        <div className="site-footer__inner">
          <p className="site-footer__disclaimer">
            <FormattedMessage id="app.footer.disclaimer" />
          </p>
          <p>
            <FormattedMessage id="app.footer.privacy" />
          </p>
          {versions === undefined ? null : (
            <p>
              <FormattedMessage
                id="app.footer.versions"
                values={{
                  methodology: <bdi>{versions.methodology}</bdi>,
                  contract: <bdi>{versions.contract}</bdi>,
                }}
              />
            </p>
          )}
          <p className="site-footer__note">
            <FormattedMessage id="app.workingName" />
          </p>
        </div>
      </footer>
    </div>
  );
}
