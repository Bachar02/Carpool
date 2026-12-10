import { FormattedMessage } from 'react-intl';
import type { ReferenceOutcome } from '../../api/types';
import type { SubmissionFailure } from './EvaluationPage';
import { PROBLEM_MESSAGES, lookup } from './presentation/messageIds';
import { Value } from './presentation/useFormat';

export function ReferenceSkeleton() {
  return (
    <div className="card card--form skeleton-group" aria-busy="true">
      <p className="visually-hidden" role="status">
        <FormattedMessage id="reference.loading" />
      </p>
      <span className="skeleton skeleton--title" aria-hidden="true" />
      <span className="skeleton skeleton--field" aria-hidden="true" />
      <span className="skeleton skeleton--field" aria-hidden="true" />
      <span className="skeleton skeleton--field" aria-hidden="true" />
    </div>
  );
}

export function ResultsSkeleton() {
  return (
    <div className="skeleton-group" aria-hidden="true">
      <span className="skeleton skeleton--title" />
      <span className="skeleton skeleton--hero" />
      <span className="skeleton skeleton--block" />
      <span className="skeleton skeleton--line" />
    </div>
  );
}

export function ReferenceError({
  outcome,
  onRetry,
}: {
  outcome: Exclude<ReferenceOutcome, { kind: 'ok' }>;
  onRetry: () => void;
}) {
  let body;
  switch (outcome.kind) {
    case 'network_error':
      body = (
        <FormattedMessage
          id={outcome.reason === 'timeout' ? 'reference.error.timeout' : 'reference.error.network'}
        />
      );
      break;
    case 'mock_error':
      body = <FormattedMessage id="reference.error.mock" values={{ message: outcome.message }} />;
      break;
    case 'problem':
    case 'unexpected_response':
      body = <FormattedMessage id="reference.error.other" />;
      break;
  }
  return (
    <div className="card state-card" role="alert">
      <span className="state-card__icon" aria-hidden="true" />
      <h2 className="state-card__title">
        <FormattedMessage id="reference.error.title" />
      </h2>
      <p className="state-card__body">{body}</p>
      <button type="button" className="button button--primary" onClick={onRetry}>
        <FormattedMessage id="reference.retry" />
      </button>
    </div>
  );
}

/** Every non-validation failure of a submission. Inputs are always kept. */
export function SubmissionAlert({
  failure,
  onRetry,
}: {
  failure: SubmissionFailure;
  onRetry: () => void;
}) {
  let title = <FormattedMessage id="submit.problem.title" />;
  let body;
  let retry = true;
  switch (failure.kind) {
    case 'problem':
      body = (
        <FormattedMessage
          id={lookup(PROBLEM_MESSAGES, failure.problem.code) ?? PROBLEM_MESSAGES.unrecognized}
        />
      );
      retry = failure.problem.code !== 'payload_too_large';
      break;
    case 'network_error':
      body = (
        <FormattedMessage
          id={failure.reason === 'timeout' ? 'submit.network.timeout' : 'submit.network.network'}
        />
      );
      break;
    case 'unexpected_response':
      body = (
        <FormattedMessage
          id="submit.unexpected"
          values={{ status: <Value>{String(failure.status)}</Value> }}
        />
      );
      break;
    case 'mock_error':
      title = <FormattedMessage id="submit.mock.title" />;
      body = <FormattedMessage id="submit.mock.body" values={{ message: failure.message }} />;
      retry = false;
      break;
  }
  return (
    <div className={`alert${failure.kind === 'mock_error' ? ' alert--mock' : ''}`} role="alert">
      <p className="alert__title">{title}</p>
      <p className="alert__body">{body}</p>
      {retry ? (
        <button
          type="button"
          className="button button--secondary"
          onClick={(event) => {
            // This alert is removed when the retry starts: keep focus on the form's submit button.
            event.currentTarget
              .closest('form')
              ?.querySelector<HTMLButtonElement>('button[type="submit"]')
              ?.focus();
            onRetry();
          }}
        >
          <FormattedMessage id="submit.retry" />
        </button>
      ) : null}
    </div>
  );
}
