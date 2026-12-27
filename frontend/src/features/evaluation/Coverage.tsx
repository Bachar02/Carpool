import { FormattedMessage } from 'react-intl';

/** What the estimate covers and leaves out; shown before there is a result. */
export function Coverage() {
  return (
    <dl className="coverage">
      <div>
        <dt>
          <FormattedMessage id="empty.covers.title" />
        </dt>
        <dd>
          <FormattedMessage id="empty.covers.body" />
        </dd>
      </div>
      <div>
        <dt>
          <FormattedMessage id="empty.excludes.title" />
        </dt>
        <dd>
          <FormattedMessage id="empty.excludes.body" />
        </dd>
      </div>
    </dl>
  );
}
