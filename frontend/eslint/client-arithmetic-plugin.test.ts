// @vitest-environment node
// RuleTester cases for the local plugin (review Q-100): every wrapped-operand and global-alias
// bypass from the wave-3 re-review is rejected, and ordinary code is accepted.
import { RuleTester } from 'eslint';
import tseslint from 'typescript-eslint';
import { describe, it } from 'vitest';
import { clientArithmeticPlugin } from './client-arithmetic-plugin.js';

RuleTester.describe = describe;
RuleTester.it = it;
RuleTester.itOnly = it.only;

const ruleTester = new RuleTester({ languageOptions: { parser: tseslint.parser } });
const rules = clientArithmeticPlugin.rules ?? {};
const apiValueOperators = rules['api-value-operators'];
const noGlobalObjectAlias = rules['no-global-object-alias'];
if (apiValueOperators === undefined || noGlobalObjectAlias === undefined) {
  throw new Error('client-arithmetic plugin rules are missing');
}

const addition = [{ messageId: 'addition' }];
const relational = [{ messageId: 'relational' }];

ruleTester.run('api-value-operators', apiValueOperators, {
  valid: [
    "const s = 'a' + 'b';",
    "const s = (a.label ?? '') + (b.label as string);",
    'const same = a.amount === b.amount;',
    'const ok = items.length > 0;',
    "const above = r.comparison.position === 'above_range';",
    'const x = a[key] + b;',
    'const x = (a.value, b.label) + c;',
  ],
  invalid: [
    { code: 'const x = a.amount + b.amount;', errors: addition },
    { code: "const x = a['amount'] + b;", errors: addition },
    { code: 'const x = a[`amount`] + b;', errors: addition },
    { code: 'const x = a?.amount + b;', errors: addition },
    { code: 'const { amount } = a; const x = amount + b;', errors: addition },
    // Q-100 wrapped forms
    { code: "const x = (a.value ?? '') > (b.value ?? '');", errors: relational },
    { code: 'const x = (a.value as string) < (b.value as string);', errors: relational },
    { code: 'const x = (a.amount as string) + (b.amount as string);', errors: addition },
    { code: "const x = (a.amount satisfies string) + 'x';", errors: addition },
    { code: "const x = (o?.['amount'] ?? '') + 'x';", errors: addition },
    { code: 'const x = a.amount! + b;', errors: addition },
    { code: 'const x = (<string>a.amount) + b;', errors: addition },
    { code: "const x = (a.high || '0') >= limit;", errors: relational },
    { code: 'const x = (flag && a.low) <= limit;', errors: relational },
    { code: 'const x = (c ? a.point : b.point) > limit;', errors: relational },
    { code: 'const x = (log(), a.total) + b;', errors: addition },
  ],
});

const alias = [{ messageId: 'alias' }];

ruleTester.run('no-global-object-alias', noGlobalObjectAlias, {
  valid: [
    'const href = window.location.href;',
    'globalThis.addEventListener("x", f);',
    'const self = { a: 1 }; use(self);', // a local binding, not the global object
    'const o = { window: 1 }; use(o.window);',
  ],
  invalid: [
    { code: 'const g = globalThis; g.Math.round(1.5);', errors: alias },
    { code: 'const w = window;', errors: alias },
    { code: "Reflect.get(self, 'Math');", errors: alias },
    { code: 'use(globalThis);', errors: alias },
    { code: 'const { Math: M } = window;', errors: alias },
  ],
});
