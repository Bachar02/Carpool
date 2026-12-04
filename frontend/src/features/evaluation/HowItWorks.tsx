import { FormattedMessage } from 'react-intl';

const STEPS = [
  { n: '1', title: 'empty.step1.title', body: 'empty.step1.body' },
  { n: '2', title: 'empty.step2.title', body: 'empty.step2.body' },
  { n: '3', title: 'empty.step3.title', body: 'empty.step3.body' },
] as const;

/** Landing content below the search, before a journey is started. */
export function HowItWorks() {
  return (
    <div className="landing">
      <h2 className="landing__heading">
        <FormattedMessage id="empty.heading" />
      </h2>
      <ol className="how-it-works">
        {STEPS.map((step) => (
          <li key={step.n}>
            <span className="how-it-works__number" aria-hidden="true">
              {step.n}
            </span>
            <p className="how-it-works__title">
              <FormattedMessage id={step.title} />
            </p>
            <p className="how-it-works__body">
              <FormattedMessage id={step.body} />
            </p>
          </li>
        ))}
      </ol>
      <div className="coverage">
        <div className="coverage__item">
          <p className="coverage__title">
            <FormattedMessage id="empty.covers.title" />
          </p>
          <p>
            <FormattedMessage id="empty.covers.body" />
          </p>
        </div>
        <div className="coverage__item coverage__item--muted">
          <p className="coverage__title">
            <FormattedMessage id="empty.excludes.title" />
          </p>
          <p>
            <FormattedMessage id="empty.excludes.body" />
          </p>
        </div>
      </div>
    </div>
  );
}
