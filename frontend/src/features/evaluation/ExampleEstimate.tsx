import { FormattedMessage } from 'react-intl';
import { EXAMPLE } from './example';
import { useFormat } from './presentation/useFormat';
import { PriceScale } from './results/PriceScale';
import { Quantity, ReceiptRow } from './results/receipt';

/** A labelled, made-up trip that shows what a result looks like before anything is entered. */
export function ExampleEstimate() {
  const fmt = useFormat();
  const { currency } = EXAMPLE;
  const money = (amount: string) => fmt.money({ amount, currency });
  const range = { ...EXAMPLE.contribution, step: '1', currency };
  const consumption = <FormattedMessage id="consumptionUnit.l_per_100km" />;
  return (
    <section className="panel example" aria-labelledby="example-heading">
      <h2 className="example__heading" id="example-heading">
        <FormattedMessage id="example.heading" />
      </h2>
      <p className="example__trip">
        <FormattedMessage
          id="example.trip"
          values={{
            distance: (
              <Quantity
                value={EXAMPLE.distanceKm}
                unit={<FormattedMessage id="distanceUnit.km" />}
              />
            ),
            count: EXAMPLE.occupants,
          }}
        />
      </p>
      <dl className="receipt">
        <ReceiptRow
          label={<FormattedMessage id="example.consumption" />}
          detail={
            <FormattedMessage
              id="example.consumption.detail"
              values={{ rated: <Quantity value={EXAMPLE.rated} unit={consumption} /> }}
            />
          }
          value={<Quantity value={EXAMPLE.used} unit={consumption} />}
        />
        <ReceiptRow
          label={<FormattedMessage id="energyType.gasoline" />}
          detail={
            <FormattedMessage
              id="receipt.energy.detail"
              values={{
                quantity: (
                  <Quantity
                    value={EXAMPLE.energyQuantity}
                    unit={<FormattedMessage id="energyUnit.l" />}
                  />
                ),
                price: money(EXAMPLE.unitPrice),
                unit: <FormattedMessage id="energyUnit.per.l" />,
              }}
            />
          }
          value={
            <FormattedMessage id="receipt.about" values={{ amount: money(EXAMPLE.energyCost) }} />
          }
        />
        <ReceiptRow
          total
          label={<FormattedMessage id="receipt.perPassenger" />}
          detail={
            <FormattedMessage
              id="receipt.shared.equal_including_driver"
              values={{ divisor: fmt.decimal('4') }}
            />
          }
          value={fmt.range(range)}
        />
      </dl>
      <PriceScale
        scale={EXAMPLE.scale}
        advertised={money(EXAMPLE.advertised)}
        range={fmt.range(range)}
      />
    </section>
  );
}
