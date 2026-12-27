// Every contract code has a message, every message id used in the UI exists, and the copy keeps
// to the neutral language rules (calculation-spec §10.3).
import { readdirSync, readFileSync, statSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { describe, expect, it } from 'vitest';
import en from '../../../i18n/messages/en.json';
import * as ids from './messageIds';

const catalogue: Record<string, string> = en;

const CODE_MAPS = {
  ENERGY_TYPE_MESSAGES: ids.ENERGY_TYPE_MESSAGES,
  DISTANCE_UNIT_MESSAGES: ids.DISTANCE_UNIT_MESSAGES,
  CONSUMPTION_UNIT_MESSAGES: ids.CONSUMPTION_UNIT_MESSAGES,
  ENERGY_UNIT_MESSAGES: ids.ENERGY_UNIT_MESSAGES,
  ENERGY_UNIT_PER_MESSAGES: ids.ENERGY_UNIT_PER_MESSAGES,
  HEADLINE_METHOD_MESSAGES: ids.HEADLINE_METHOD_MESSAGES,
  EXPENSE_KIND_MESSAGES: ids.EXPENSE_KIND_MESSAGES,
  FIELD_ERROR_MESSAGES: ids.FIELD_ERROR_MESSAGES,
  PROBLEM_MESSAGES: ids.PROBLEM_MESSAGES,
  CONFIDENCE_LEVEL_MESSAGES: ids.CONFIDENCE_LEVEL_MESSAGES,
  CONFIDENCE_FACTOR_MESSAGES: ids.CONFIDENCE_FACTOR_MESSAGES,
  POSITION_MESSAGES: ids.POSITION_MESSAGES,
  ASSUMPTION_MESSAGES: ids.ASSUMPTION_MESSAGES,
  COST_SHARING_ASSUMPTION_MESSAGES: ids.COST_SHARING_ASSUMPTION_MESSAGES,
  LIMITATION_MESSAGES: ids.LIMITATION_MESSAGES,
  WARNING_MESSAGES: ids.WARNING_MESSAGES,
  STEP_MESSAGES: ids.STEP_MESSAGES,
  SOURCE_KIND_MESSAGES: ids.SOURCE_KIND_MESSAGES,
};

/** The codes enumerated by calculation-spec §11.2 and the contract (types enforce the rest). */
const SPEC_CODES = {
  ASSUMPTION_MESSAGES: [
    'cost_sharing_method',
    'advertised_price_per_passenger',
    'distance_as_provided',
    'energy_price_as_provided',
    'energy_price_date_unknown',
    'consumption_constant_conditions',
    'consumption_band',
    'route_speed_matched',
    'official_rating_may_understate',
    'real_world_gap_applied',
    'rating_already_adjusted',
    'ev_charging_losses_may_be_excluded',
  ],
  LIMITATION_MESSAGES: [
    'excludes_vehicle_operating_costs',
    'no_tolls_included',
    'no_currency_conversion',
  ],
  WARNING_MESSAGES: [
    'consumption_outside_typical_range',
    'official_rating_below_typical_range',
    'energy_price_stale',
    'energy_price_zero',
    'toll_on_route_not_included',
  ],
};

describe('contract code messages', () => {
  it.each(Object.entries(CODE_MAPS))('%s points only to existing catalogue entries', (_n, map) => {
    for (const [code, id] of Object.entries(map)) {
      expect(catalogue[id], `${code} -> ${id}`).toBeTypeOf('string');
    }
  });

  it.each(Object.entries(SPEC_CODES))('%s covers every code of spec §11.2', (name, codes) => {
    const map: Record<string, string> = CODE_MAPS[name as keyof typeof SPEC_CODES];
    expect(Object.keys(map).sort()).toEqual([...codes].sort());
  });

  it('has a label and an explanation for every basis and sharing method', () => {
    for (const entry of [
      ...Object.values(ids.BASIS_MESSAGES),
      ...Object.values(ids.METHOD_MESSAGES),
    ]) {
      expect(catalogue[entry.label]).toBeTypeOf('string');
      expect(catalogue[entry.help]).toBeTypeOf('string');
    }
  });

  it('lookup tolerates unknown codes from a newer backend', () => {
    expect(ids.lookup(ids.WARNING_MESSAGES, 'something_new')).toBeUndefined();
    expect(ids.lookup(ids.WARNING_MESSAGES, 'toString')).toBeUndefined();
    expect(ids.lookup(ids.WARNING_MESSAGES, 'energy_price_zero')).toBe('warning.energy_price_zero');
  });
});

function sourceFiles(dir: string): string[] {
  return readdirSync(dir).flatMap((name) => {
    const path = join(dir, name);
    if (statSync(path).isDirectory()) return sourceFiles(path);
    return /\.tsx?$/.test(name) && !/\.test\.tsx?$/.test(name) ? [path] : [];
  });
}

describe('message ids used in the UI', () => {
  it('exist in the en catalogue', () => {
    const namespaces = new Set(Object.keys(catalogue).map((key) => key.split('.')[0]));
    const root = resolve(process.cwd(), 'src');
    const missing: string[] = [];
    for (const file of [...sourceFiles(join(root, 'features')), ...sourceFiles(join(root, 'ui'))]) {
      const text = readFileSync(file, 'utf8');
      for (const match of text.matchAll(/['"]([a-z][A-Za-z]*(?:\.[A-Za-z0-9_]+)+)['"]/g)) {
        const id = match[1] ?? '';
        const namespace = id.split('.')[0];
        if (namespaces.has(namespace) && catalogue[id] === undefined)
          missing.push(`${file}: ${id}`);
      }
    }
    expect(missing).toEqual([]);
  });
});

/** Words that judge drivers or offers (calculation-spec §10.3). Checked case-insensitively. */
const FORBIDDEN_WORDING = [
  /overcharg/i,
  /\bunfair/i,
  /\bfair\b/i,
  /\bfairly\b/i,
  /\bscam/i,
  /rip-?off/i,
  /\bgood deal/i,
  /\bbad deal/i,
  /\bdishonest/i,
  /\bcheat/i,
  /\bgreed/i,
  /\boverpriced/i,
  /\bbargain/i,
  /\bprofit/i,
  /\btoo (much|expensive|high)\b/i,
  /\bexploit/i,
  /\bgouging/i,
  /\bsuspicious/i,
];

describe('neutral language (spec §10.3)', () => {
  it('the catalogue contains no judging wording', () => {
    const violations = Object.entries(catalogue).flatMap(([id, message]) =>
      FORBIDDEN_WORDING.filter((pattern) => pattern.test(message)).map(
        (pattern) => `${id}: ${String(pattern)}`,
      ),
    );
    expect(violations).toEqual([]);
  });

  it('uses the approved comparison style', () => {
    expect(catalogue['comparison.position.above_range']).toBe(
      'This offer is above the estimated cost-sharing contribution range.',
    );
    expect(catalogue['form.expenses.notFuel']).toMatch(/Don’t enter fuel or charging here/);
  });
});
