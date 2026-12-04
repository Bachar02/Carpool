// @vitest-environment node
// Proves the plan §7 rule set rejects client-side arithmetic and allows ordinary UI code.
import { ESLint } from 'eslint';
import tseslint from 'typescript-eslint';
import { describe, expect, it } from 'vitest';
import { noClientArithmeticConfigs } from './no-client-arithmetic.js';

const eslint = new ESLint({
  cwd: process.cwd(),
  overrideConfigFile: true,
  overrideConfig: [
    { files: ['**/*.{ts,tsx,js,jsx,mjs,cjs}'], languageOptions: { parser: tseslint.parser } },
    ...noClientArithmeticConfigs,
  ],
});

async function ruleIds(code: string, filePath = 'src/components/Sample.tsx'): Promise<string[]> {
  const [result] = await eslint.lintText(code, { filePath });
  return (result?.messages ?? []).map((message) => message.ruleId ?? `fatal: ${message.message}`);
}

const GLOBALS = 'no-restricted-globals';
const PROPERTIES = 'no-restricted-properties';
const SYNTAX = 'no-restricted-syntax';
const IMPORTS = 'no-restricted-imports';

describe('no-client-arithmetic lint rules', () => {
  it.each([
    // Direct numeric conversion and arithmetic
    ['parseFloat', 'export const x = parseFloat(result.amount);', GLOBALS],
    ['parseInt', 'export const x = parseInt(result.divisor, 10);', GLOBALS],
    ['Number()', 'export const x = Number(result.amount);', GLOBALS],
    ['Math.*', 'export const x = Math.round(y);', GLOBALS],
    ['unary +', 'export const x = +result.amount;', SYNTAX],
    ['multiplication', 'export const x = a.amount * 2;', SYNTAX],
    ['division', 'export const x = total / divisor;', SYNTAX],
    ['subtraction', 'export const x = advertised - point;', SYNTAX],
    ['compound assignment', 'let t = 0; t += 1; export { t };', SYNTAX],
    ['negation', 'export const x = -value;', SYNTAX],
    ['toFixed', 'export const x = y.toFixed(2);', PROPERTIES],
    ['Intl.NumberFormat', "export const f = new Intl.NumberFormat('en');", PROPERTIES],
    ['intl.formatNumber', 'export const s = intl.formatNumber(1.5);', PROPERTIES],
    [
      'FormattedNumber',
      "import { FormattedNumber } from 'react-intl'; export { FormattedNumber };",
      IMPORTS,
    ],
    // `+` on API value fields, in every access form (Q-88)
    ['adding API fields', 'export const x = a.amount + b.amount;', SYNTAX],
    ['adding computed fields', "export const x = a['amount'] + b;", SYNTAX],
    ['adding optional-chained fields', 'export const x = a?.amount + b;', SYNTAX],
    ['adding destructured fields', 'const { amount } = a; export const x = amount + b;', SYNTAX],
    // Relational comparison of API value fields (Q-90)
    ['comparing API fields', 'export const x = a.amount > b.amount;', SYNTAX],
    ['comparing computed fields', "export const x = a['high'] <= limit;", SYNTAX],
    ['comparing optional-chained fields', 'export const x = limit >= r?.low;', SYNTAX],
    ['comparing destructured fields', 'const { point } = r; export const x = point < 5;', SYNTAX],
    // Global-object access to banned globals (Q-88)
    ['globalThis.Number', 'export const x = globalThis.Number(s);', PROPERTIES],
    ['window.Math', 'export const x = window.Math.round(y);', PROPERTIES],
    ['self.parseFloat', 'export const x = self.parseFloat(s);', PROPERTIES],
    ['globalThis.Intl', "export const f = new globalThis.Intl.NumberFormat('en');", PROPERTIES],
    // Bitwise truncation (Q-88)
    ['double tilde', 'export const x = ~~y;', 'no-bitwise'],
    ['bitwise or 0', 'export const x = y | 0;', 'no-bitwise'],
    ['shift', 'export const x = y >> 0;', 'no-bitwise'],
    // Decimal and math libraries (Q-88)
    ['decimal.js', "import Decimal from 'decimal.js'; export { Decimal };", IMPORTS],
    ['big.js', "import Big from 'big.js'; export { Big };", IMPORTS],
    ['bignumber.js', "import { BigNumber } from 'bignumber.js'; export { BigNumber };", IMPORTS],
    ['mathjs', "import { add } from 'mathjs'; export { add };", IMPORTS],
    ['lodash named math', "import { round } from 'lodash'; export { round };", IMPORTS],
    ['lodash path math', "import sum from 'lodash/sum'; export { sum };", IMPORTS],
    // JSON.parse outside src/api (Q-88)
    ['JSON.parse in a component', 'export const x = JSON.parse(a.amount) as unknown;', PROPERTIES],
  ])('rejects %s', async (_name, code, expectedRule) => {
    expect(await ruleIds(code)).toContain(expectedRule);
  });

  it('allows ordinary UI code', async () => {
    const code = [
      "import { FormattedMessage } from 'react-intl';",
      "import { formatMoney } from '../format';",
      "import { debounce } from 'lodash';",
      "export const label = 'a' + 'b';",
      'export const text = formatMoney(result.calculation.energy_cost, locale);',
      'export const offset = -1;',
      'export const ok = items.length > 0 && FormattedMessage !== undefined;',
      "export const above = result.comparison.position === 'above_range';",
      'export const locale = new Intl.Locale(tag);',
      'export { debounce };',
    ].join('\n');
    expect(await ruleIds(code)).toEqual([]);
  });

  it('allows JSON.parse in src/api/ and in tests, but not elsewhere', async () => {
    const code = 'export const x: unknown = JSON.parse(text);';
    expect(await ruleIds(code, 'src/api/client.ts')).toEqual([]);
    expect(await ruleIds(code, 'src/components/Thing.test.ts')).toEqual([]);
    expect(await ruleIds(code, 'src/i18n/locales.ts')).toContain(PROPERTIES);
  });

  it('applies to JavaScript files in src/ too (Q-93)', async () => {
    for (const filePath of ['src/legacy.js', 'src/util.mjs', 'src/widget.jsx', 'src/old.cjs']) {
      expect(await ruleIds('export const x = a * 2;', filePath), filePath).toContain(SYNTAX);
    }
  });

  it('exempts the allow-listed src/format/ directory', async () => {
    const code = "export const f = new Intl.NumberFormat('en'); export const n = Number('1') * 2;";
    expect(await ruleIds(code, 'src/format/decimal.ts')).toEqual([]);
    expect(await ruleIds(code, 'src/components/Sample.ts')).not.toEqual([]);
  });
});
