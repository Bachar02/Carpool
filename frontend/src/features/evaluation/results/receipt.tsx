import type { ReactNode } from 'react';
import { FormattedMessage } from 'react-intl';
import { useFormat } from '../presentation/useFormat';

export function Quantity({ value, unit }: { value: string; unit: ReactNode }) {
  const fmt = useFormat();
  return <FormattedMessage id="quantity.withUnit" values={{ value: fmt.decimal(value), unit }} />;
}

/** One line of the itemised estimate: what it is, how it is worked out, and the amount. */
export function ReceiptRow({
  label,
  detail,
  value,
  total = false,
}: {
  label: ReactNode;
  detail?: ReactNode;
  value: ReactNode;
  /** The line that sums up the ones above it. */
  total?: boolean;
}) {
  return (
    <div className={`receipt__row${total ? ' receipt__row--total' : ''}`}>
      <dt>
        <span className="receipt__label">{label}</span>
        {detail === undefined ? null : <span className="receipt__detail">{detail}</span>}
      </dt>
      <dd>{value}</dd>
    </div>
  );
}
