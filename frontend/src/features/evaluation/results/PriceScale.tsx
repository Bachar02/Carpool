import type { ReactNode } from 'react';
import { FormattedMessage } from 'react-intl';
import type { PriceScale as Scale } from '../../../api/types';

function percent(value: string): string {
  return `${value}%`;
}

/**
 * The advertised price against the estimated range on one axis that starts at zero. Positions come
 * from the service (calculation-spec §10.4); nothing is computed here. The drawing is decorative:
 * the two figures are written underneath, and the axis runs left to right in every language.
 */
export function PriceScale({
  scale,
  advertised,
  range,
}: {
  scale: Scale | undefined;
  advertised: ReactNode;
  range: ReactNode;
}) {
  return (
    <div className="price-scale">
      {scale === undefined ? null : (
        <svg className="price-scale__plot" aria-hidden="true" focusable="false">
          <line className="price-scale__axis" x1="0" x2="100%" y1="22" y2="22" />
          <line className="price-scale__zero" x1="1" x2="1" y1="16" y2="28" />
          <line
            className="price-scale__range"
            x1={percent(scale.low_percent)}
            x2={percent(scale.high_percent)}
            y1="22"
            y2="22"
          />
          <line
            className="price-scale__offer"
            x1={percent(scale.advertised_percent)}
            x2={percent(scale.advertised_percent)}
            y1="4"
            y2="40"
          />
        </svg>
      )}
      <dl className="price-scale__legend">
        <div>
          <dt>
            <span className="price-scale__key price-scale__key--range" aria-hidden="true" />
            <FormattedMessage id="comparison.estimated" />
          </dt>
          <dd>{range}</dd>
        </div>
        <div>
          <dt>
            <span className="price-scale__key price-scale__key--offer" aria-hidden="true" />
            <FormattedMessage id="comparison.advertised" />
          </dt>
          <dd>{advertised}</dd>
        </div>
      </dl>
    </div>
  );
}
