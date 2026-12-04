// @vitest-environment node
// Proves the plan §7 rule set rejects client-side arithmetic and allows ordinary UI code.
import { ESLint } from 'eslint';
import tseslint from 'typescript-eslint';
import { describe, expect, it } from 'vitest';
import {
  noClientArithmeticFiles,
  noClientArithmeticIgnores,
  noClientArithmeticRules,
} from './no-client-arithmetic.js';

const eslint = new ESLint({
  cwd: process.cwd(),
  overrideConfigFile: true,
  overrideConfig: [
    { files: ['**/*.{ts,tsx}'], languageOptions: { parser: tseslint.parser } },
    {
      files: noClientArithmeticFiles,
      ignores: noClientArithmeticIgnores,
      rules: noClientArithmeticRules,
    },
  ],
});

async function ruleIds(code: string, filePath = 'src/components/Sample.tsx'): Promise<string[]> {
  const [result] = await eslint.lintText(code, { filePath });
  return (result?.messages ?? []).map((message) => message.ruleId ?? `fatal: ${message.message}`);
}

describe('no-client-arithmetic lint rules', () => {
  it.each([
    ['parseFloat', 'export const x = parseFloat(result.amount);', 'no-restricted-globals'],
    ['parseInt', 'export const x = parseInt(result.divisor, 10);', 'no-restricted-globals'],
    ['Number()', 'export const x = Number(result.amount);', 'no-restricted-globals'],
    ['Math.*', 'export const x = Math.round(y);', 'no-restricted-globals'],
    ['unary +', 'export const x = +result.amount;', 'no-restricted-syntax'],
    ['multiplication', 'export const x = a.amount * 2;', 'no-restricted-syntax'],
    ['division', 'export const x = total / divisor;', 'no-restricted-syntax'],
    ['subtraction', 'export const x = advertised - point;', 'no-restricted-syntax'],
    ['adding API fields', 'export const x = a.amount + b.amount;', 'no-restricted-syntax'],
    ['compound assignment', 'let t = 0; t += 1; export { t };', 'no-restricted-syntax'],
    ['negation', 'export const x = -value;', 'no-restricted-syntax'],
    ['toFixed', 'export const x = y.toFixed(2);', 'no-restricted-properties'],
    [
      'Intl.NumberFormat',
      "export const f = new Intl.NumberFormat('en');",
      'no-restricted-properties',
    ],
    ['intl.formatNumber', 'export const s = intl.formatNumber(1.5);', 'no-restricted-properties'],
    [
      'FormattedNumber',
      "import { FormattedNumber } from 'react-intl'; export { FormattedNumber };",
      'no-restricted-imports',
    ],
  ])('rejects %s', async (_name, code, expectedRule) => {
    expect(await ruleIds(code)).toContain(expectedRule);
  });

  it('allows ordinary UI code', async () => {
    const code = [
      "import { FormattedMessage } from 'react-intl';",
      "import { formatMoney } from '../format';",
      "export const label = 'a' + 'b';",
      'export const text = formatMoney(result.calculation.energy_cost, locale);',
      'export const offset = -1;',
      'export const ok = items.length > 0 && FormattedMessage !== undefined;',
    ].join('\n');
    expect(await ruleIds(code)).toEqual([]);
  });

  it('exempts the allow-listed src/format/ directory', async () => {
    const code = "export const f = new Intl.NumberFormat('en'); export const n = Number('1') * 2;";
    expect(await ruleIds(code, 'src/format/decimal.ts')).toEqual([]);
    expect(await ruleIds(code, 'src/components/Sample.ts')).not.toEqual([]);
  });
});
