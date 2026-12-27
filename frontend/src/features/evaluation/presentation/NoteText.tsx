import { FormattedMessage } from 'react-intl';
import type { ConsumptionUnit } from '../../../api/types';
import { Value, useFormat } from './useFormat';
import {
  ASSUMPTION_MESSAGES,
  CONSUMPTION_UNIT_MESSAGES,
  COST_SHARING_ASSUMPTION_MESSAGES,
  LIMITATION_MESSAGES,
  WARNING_MESSAGES,
  lookup,
} from './messageIds';

/**
 * Any explanation note as received. Typed loosely on purpose: a newer backend may send codes or
 * params this client does not know, and they must never crash the page.
 */
export interface LooseNote {
  code: string;
  params?: Readonly<Record<string, string>>;
}

export type NoteKind = 'assumption' | 'limitation' | 'warning';

function param(note: LooseNote, name: string): string {
  return note.params?.[name] ?? '';
}

export function UnitLabel({ unit }: { unit: string }) {
  const id = lookup<ConsumptionUnit, string>(CONSUMPTION_UNIT_MESSAGES, unit);
  return id === undefined ? <>{unit}</> : <FormattedMessage id={id} />;
}

/** Localized text for one assumption, limitation or warning, with its params formatted. */
export function NoteText({ kind, note }: { kind: NoteKind; note: LooseNote }) {
  const fmt = useFormat();
  const typicalRange = () => ({
    min: fmt.decimal(param(note, 'typical_min')),
    max: fmt.decimal(param(note, 'typical_max')),
    unit: <UnitLabel unit={param(note, 'unit')} />,
  });

  if (kind === 'assumption') {
    if (note.code === 'cost_sharing_method') {
      const id =
        lookup(COST_SHARING_ASSUMPTION_MESSAGES, param(note, 'method')) ??
        'assumption.cost_sharing_method.other';
      return <FormattedMessage id={id} values={{ divisor: fmt.decimal(param(note, 'divisor')) }} />;
    }
    if (note.code === 'consumption_band') {
      return (
        <FormattedMessage
          id="assumption.consumption_band"
          values={{
            basis: param(note, 'basis'),
            lower: fmt.decimal(param(note, 'lower_pct')),
            upper: fmt.decimal(param(note, 'upper_pct')),
          }}
        />
      );
    }
    if (note.code === 'real_world_gap_applied') {
      return (
        <FormattedMessage
          id="assumption.real_world_gap_applied"
          values={{ percent: fmt.decimal(param(note, 'gap_percent')) }}
        />
      );
    }
    const id = lookup(ASSUMPTION_MESSAGES, note.code);
    if (id !== undefined) return <FormattedMessage id={id} />;
  }

  if (kind === 'limitation') {
    if (note.code === 'no_currency_conversion') {
      return (
        <FormattedMessage
          id="limitation.no_currency_conversion"
          values={{
            estimate_currency: <Value>{param(note, 'estimate_currency')}</Value>,
            advertised_currency: <Value>{param(note, 'advertised_currency')}</Value>,
          }}
        />
      );
    }
    const id = lookup(LIMITATION_MESSAGES, note.code);
    if (id !== undefined) return <FormattedMessage id={id} />;
  }

  if (kind === 'warning') {
    if (
      note.code === 'consumption_outside_typical_range' ||
      note.code === 'official_rating_below_typical_range'
    ) {
      return <FormattedMessage id={WARNING_MESSAGES[note.code]} values={typicalRange()} />;
    }
    if (note.code === 'energy_price_stale') {
      return (
        <FormattedMessage
          id="warning.energy_price_stale"
          values={{
            date: fmt.date(param(note, 'observed_on')),
            age: fmt.decimal(param(note, 'age_days')),
          }}
        />
      );
    }
    const id = lookup(WARNING_MESSAGES, note.code);
    if (id !== undefined) return <FormattedMessage id={id} />;
  }

  return <FormattedMessage id="note.unknown" values={{ code: <Value>{note.code}</Value> }} />;
}
