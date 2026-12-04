import { FormattedMessage } from 'react-intl';
import type { ConfidenceLevel } from '../../../api/types';
import { CONFIDENCE_LEVEL_MESSAGES, lookup } from '../presentation/messageIds';

/** Confidence level as a badge. The three levels use neutral styling, never good/bad colours. */
export function ConfidenceBadge({ level }: { level: ConfidenceLevel }) {
  const id = lookup(CONFIDENCE_LEVEL_MESSAGES, level);
  return (
    <span className={`badge badge--confidence badge--confidence-${level}`}>
      <span className="confidence-meter" aria-hidden="true">
        <span />
        <span />
        <span />
      </span>
      <FormattedMessage
        id="confidence.badge"
        values={{ level: id === undefined ? level : <FormattedMessage id={id} /> }}
      />
    </span>
  );
}
