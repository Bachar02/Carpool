// "No client-side business arithmetic" (M1 execution plan §7, calculation-spec §9).
//
// The backend is the only place that calculates, rounds, compares or converts business values.
// These rules apply to every source file in src/ (TypeScript and JavaScript, tests included)
// EXCEPT src/format/ (exact Intl formatting of backend strings) and src/api/generated/.
// They are deliberately blunt: a type-unaware rule cannot tell whether an operand came from the
// API, so arithmetic and numeric parsing are banned outright. A genuine non-business need (e.g. a
// layout index) requires `// eslint-disable-next-line <rule> -- <reason>`, checked in review.
// Residual bypasses (reduce callbacks, renamed variables, ...) are a review-checklist item in
// frontend/README.md. Custom rules live in ./client-arithmetic-plugin.js.

import {
  API_VALUE_FIELDS,
  clientArithmeticPlugin,
  GLOBAL_OBJECT_NAMES,
} from './client-arithmetic-plugin.js';

export { API_VALUE_FIELDS };

const NUMERIC_GLOBALS = ['parseFloat', 'parseInt', 'Number', 'Math', 'BigInt', 'isNaN', 'isFinite'];
/** Typed arrays and DataView convert to binary floats/integers (review Q-100). */
const BINARY_NUMBER_GLOBALS = [
  'Float16Array',
  'Float32Array',
  'Float64Array',
  'Int8Array',
  'Int16Array',
  'Int32Array',
  'Uint8Array',
  'Uint8ClampedArray',
  'Uint16Array',
  'Uint32Array',
  'BigInt64Array',
  'BigUint64Array',
  'DataView',
];
const EVAL_GLOBALS = ['eval', 'Function'];
const RESTRICTED_GLOBALS = [...NUMERIC_GLOBALS, ...BINARY_NUMBER_GLOBALS, ...EVAL_GLOBALS];

const NUMERIC_GLOBAL_MESSAGE =
  'Business values are backend decimal strings: do not parse or compute them in the client ' +
  '(plan §7). Format them via src/format/.';

/** Decimal, money and math libraries: a "proper" client-side calculation is still forbidden. */
const MATH_LIBRARY_PATTERNS = [
  'decimal.js',
  'decimal.js-light',
  'big.js',
  'bignumber.js',
  'mathjs',
  'mathjs/*',
  'dinero.js',
  '@dinero.js/*',
  'currency.js',
  'numeral',
  'accounting',
  'accounting-js',
  'fraction.js',
];
const LODASH_MATH_FUNCTIONS = [
  'add',
  'ceil',
  'divide',
  'floor',
  'max',
  'maxBy',
  'mean',
  'meanBy',
  'min',
  'minBy',
  'multiply',
  'round',
  'subtract',
  'sum',
  'sumBy',
  'clamp',
  'inRange',
  'toNumber',
  'toInteger',
  'toFinite',
  'toSafeInteger',
];
// gitignore-style patterns have no brace expansion, so the per-function paths are listed.
MATH_LIBRARY_PATTERNS.push(
  ...LODASH_MATH_FUNCTIONS.flatMap((fn) => [
    `lodash/${fn}`,
    `lodash-es/${fn}`,
    `lodash.${fn.toLowerCase()}`,
  ]),
);

const LIBRARY_MESSAGE =
  'Do not calculate business values in the client, even with a decimal or math library (plan §7).';

/**
 * @param {{ banJsonParse: boolean }} options
 * @returns {import('eslint').Linter.RulesRecord}
 */
function buildRules({ banJsonParse }) {
  return {
    'no-bitwise': 'error',
    // `n++` coerces strings to numbers; plain for-loop counters stay allowed (review Q-100).
    'no-plusplus': ['error', { allowForLoopAfterthoughts: true }],
    'no-eval': 'error',
    'no-implied-eval': 'error',
    'no-new-func': 'error',
    'client-arithmetic/api-value-operators': 'error',
    'client-arithmetic/no-global-object-alias': 'error',
    'no-restricted-globals': [
      'error',
      ...RESTRICTED_GLOBALS.map((name) => ({ name, message: NUMERIC_GLOBAL_MESSAGE })),
    ],
    'no-restricted-properties': [
      'error',
      // globalThis.Number(...), window.Math.round(...), self.parseFloat(...), window.Intl,
      // window.Float64Array, window.eval, and self-references such as window.globalThis.
      ...GLOBAL_OBJECT_NAMES.flatMap((object) =>
        [...RESTRICTED_GLOBALS, 'Intl', ...GLOBAL_OBJECT_NAMES].map((property) => ({
          object,
          property,
          message: `Access ${property} directly (it is restricted for business values); see plan §7.`,
        })),
      ),
      {
        object: 'Intl',
        property: 'NumberFormat',
        message: 'Number formatting lives only in src/format/ (exact, no rounding).',
      },
      { property: 'toFixed', message: 'toFixed rounds; format backend strings via src/format/.' },
      { property: 'toPrecision', message: 'toPrecision rounds; use src/format/.' },
      { property: 'toLocaleString', message: 'toLocaleString rounds numbers; use src/format/.' },
      {
        property: 'formatNumber',
        message: 'react-intl formatNumber takes a float and rounds; use src/format/.',
      },
      { property: 'valueAsNumber', message: 'Keep user input as strings; the backend validates.' },
      ...(banJsonParse
        ? [
            {
              object: 'JSON',
              property: 'parse',
              message:
                'JSON.parse turns decimal strings into floats; only src/api/ parses JSON (plan §7).',
            },
          ]
        : []),
    ],
    'no-restricted-imports': [
      'error',
      {
        paths: [
          {
            name: 'react-intl',
            importNames: ['FormattedNumber', 'FormattedNumberParts', 'FormattedPlural'],
            message: 'These take floats and may round; format backend strings via src/format/.',
          },
          ...['lodash', 'lodash-es'].map((name) => ({
            name,
            importNames: LODASH_MATH_FUNCTIONS,
            message: LIBRARY_MESSAGE,
          })),
        ],
        patterns: [{ group: MATH_LIBRARY_PATTERNS, message: LIBRARY_MESSAGE }],
      },
    ],
    'no-restricted-syntax': [
      'error',
      {
        selector: ['-', '*', '/', '%', '**']
          .map((operator) => `BinaryExpression[operator='${operator}']`)
          .join(', '),
        message: 'Arithmetic is not allowed in the client; the backend calculates (plan §7).',
      },
      {
        selector: ['+=', '-=', '*=', '/=', '%=', '**=']
          .map((operator) => `AssignmentExpression[operator='${operator}']`)
          .join(', '),
        message: 'Compound arithmetic assignment is not allowed in the client (plan §7).',
      },
      {
        selector: "UnaryExpression[operator='+']",
        message: 'Unary + converts strings to floats; business values stay strings (plan §7).',
      },
      {
        selector: "UnaryExpression[operator='-'][argument.type!='Literal']",
        message: 'Negating values is arithmetic; the backend provides signed values (plan §7).',
      },
      // `+` and `< > <= >=` on API value fields: client-arithmetic/api-value-operators.
    ],
  };
}

const SOURCE_FILES = ['src/**/*.{ts,tsx,mts,cts,js,jsx,mjs,cjs}'];
const EXEMPT = ['src/format/**', 'src/api/generated/**'];

/** Flat-config objects for eslint.config.js (the later one overrides the earlier per rule). */
export const noClientArithmeticConfigs = [
  {
    name: 'no-client-arithmetic/all-src',
    files: SOURCE_FILES,
    plugins: { 'client-arithmetic': clientArithmeticPlugin },
    ignores: EXEMPT,
    rules: buildRules({ banJsonParse: false }),
  },
  {
    // JSON parsing is the API layer's job; tests may read JSON files (fixtures, manifest).
    name: 'no-client-arithmetic/json-parse-outside-api',
    files: SOURCE_FILES,
    plugins: { 'client-arithmetic': clientArithmeticPlugin },
    ignores: [...EXEMPT, 'src/api/**', 'src/**/*.test.*', 'src/test/**'],
    rules: buildRules({ banJsonParse: true }),
  },
];
