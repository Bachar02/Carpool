import { useMemo, type ReactNode } from 'react';
import { useIntl } from 'react-intl';
import { formatDateOnly, formatDecimal, formatMoney, formatUtcTimestamp } from '../../../format';
import type { PresentedRange } from '../../../api/types';

/**
 * Formatting for backend strings, bound to the current locale. Everything goes through
 * src/format/ (exact, never rounded). Values are wrapped in <bdi> so that numbers and currency
 * symbols keep their order in right-to-left text (review Q-95).
 */
export interface Formatters {
  locale: string;
  money: (money: { amount: string; currency: string }) => ReactNode;
  decimal: (value: string) => ReactNode;
  moneyText: (money: { amount: string; currency: string }) => string;
  decimalText: (value: string) => string;
  /** A presented range as "low – high" (two backend strings; nothing is computed). */
  range: (range: PresentedRange) => ReactNode;
  point: (range: PresentedRange) => ReactNode;
  date: (value: string) => ReactNode;
  timestamp: (value: string) => ReactNode;
}

export function Value({ children }: { children: ReactNode }) {
  return <bdi className="value">{children}</bdi>;
}

export function useFormat(): Formatters {
  const intl = useIntl();
  const { locale } = intl;
  return useMemo(() => {
    const moneyText = (money: { amount: string; currency: string }) => formatMoney(money, locale);
    const decimalText = (value: string) => formatDecimal(value, locale);
    return {
      locale,
      moneyText,
      decimalText,
      money: (money) => <Value>{moneyText(money)}</Value>,
      decimal: (value) => <Value>{decimalText(value)}</Value>,
      range: (range) =>
        intl.formatMessage(
          { id: 'range.money' },
          {
            low: (
              <Value key="low">{moneyText({ amount: range.low, currency: range.currency })}</Value>
            ),
            high: (
              <Value key="high">
                {moneyText({ amount: range.high, currency: range.currency })}
              </Value>
            ),
          },
        ),
      point: (range) => (
        <Value>{moneyText({ amount: range.point, currency: range.currency })}</Value>
      ),
      date: (value) => <Value>{formatDateOnly(value, locale)}</Value>,
      timestamp: (value) => <Value>{formatUtcTimestamp(value, locale)}</Value>,
    };
  }, [intl, locale]);
}
