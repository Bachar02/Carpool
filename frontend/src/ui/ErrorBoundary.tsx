import { Component, type ReactNode } from 'react';
import { FormattedMessage } from 'react-intl';
import { AppShell } from './AppShell';

/**
 * Last resort for an unexpected rendering error: says so and offers a reload, instead of leaving a
 * blank page. React itself logs the error to the browser console; nothing is sent anywhere.
 */
export class ErrorBoundary extends Component<
  { children: ReactNode; onReload?: () => void },
  { failed: boolean }
> {
  override state = { failed: false };

  static getDerivedStateFromError() {
    return { failed: true };
  }

  override render() {
    if (!this.state.failed) return this.props.children;
    const reload =
      this.props.onReload ??
      (() => {
        window.location.reload();
      });
    return (
      <AppShell>
        <div className="page">
          <div className="panel state-card" role="alert">
            <h1 className="state-card__title">
              <FormattedMessage id="crash.title" />
            </h1>
            <p>
              <FormattedMessage id="crash.body" />
            </p>
            <button type="button" className="button button--primary" onClick={reload}>
              <FormattedMessage id="crash.reload" />
            </button>
          </div>
        </div>
      </AppShell>
    );
  }
}
