import type { ReactNode } from 'react';
import { FormattedMessage } from 'react-intl';
import type { LookupFailureReason } from '../../api/lookups';

const FAILURE_MESSAGES: Readonly<Record<LookupFailureReason, string>> = {
  no_route: 'lookup.error.no_route',
  rate_limited: 'lookup.error.rate_limited',
  timeout: 'lookup.error.timeout',
  network: 'lookup.error.network',
  unavailable: 'lookup.error.unavailable',
};

export function LookupLoading({ id }: { id: string }) {
  return (
    <p className="lookup-loading" role="status">
      <span className="spinner" aria-hidden="true" />
      <FormattedMessage id={id} />
    </p>
  );
}

/** A failed lookup: what happened, a retry, and the manual way forward. */
export function LookupError({
  reason,
  onRetry,
  children,
}: {
  reason: LookupFailureReason;
  onRetry: () => void;
  children?: ReactNode;
}) {
  return (
    <div className="lookup-error" role="alert">
      <p>
        <FormattedMessage id={FAILURE_MESSAGES[reason]} />
      </p>
      <div className="lookup-error__actions">
        <button type="button" className="button button--secondary" onClick={onRetry}>
          <FormattedMessage id="lookup.retry" />
        </button>
        {children}
      </div>
    </div>
  );
}
