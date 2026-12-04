// "No client-side business arithmetic" (M1 execution plan §7, calculation-spec §9).
//
// The backend is the only place that calculates, rounds or converts. These rules apply to every
// file in src/ EXCEPT src/format/ (exact Intl formatting of backend strings) and
// src/api/generated/ (generated contract types). They are deliberately blunt: arithmetic
// operators and numeric parsing are banned outright, because a type-unaware rule cannot tell
// whether an operand came from an API value. A genuine non-business need (e.g. a layout index)
// requires an `// eslint-disable-next-line <rule> -- <reason>` comment that is checked in review.

/** Property names that carry backend decimal strings or numeric results in the contract. */
const API_VALUE_FIELDS = [
  'amount',
  'value',
  'low',
  'point',
  'high',
  'step',
  'difference_from_point',
  'cost_sharing_divisor',
  'occupant_count',
  'energy_cost',
  'trip_expenses',
  'contribution',
  'total',
  'divisor',
  'canonical_amount',
  'canonical_value',
  'distance_km',
  'energy_quantity',
  'unit_price',
];
const API_FIELD_REGEX = `/^(${API_VALUE_FIELDS.join('|')})$/`;

const NUMERIC_GLOBAL_MESSAGE =
  'Business values are backend decimal strings: do not parse or compute them in the client ' +
  '(plan §7). Format them via src/format/.';

/** @type {import('eslint').Linter.RulesRecord} */
export const noClientArithmeticRules = {
  'no-restricted-globals': [
    'error',
    ...['parseFloat', 'parseInt', 'Number', 'Math', 'BigInt', 'isNaN', 'isFinite'].map((name) => ({
      name,
      message: NUMERIC_GLOBAL_MESSAGE,
    })),
  ],
  'no-restricted-properties': [
    'error',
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
      ],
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
    {
      selector: `BinaryExpression[operator='+'] > MemberExpression[property.name=${API_FIELD_REGEX}]`,
      message:
        'Do not add API value fields (concatenation of decimal strings included); ' +
        'use src/format/ and ICU messages.',
    },
  ],
};

/** Files the rules apply to, and the allow-listed exceptions. */
export const noClientArithmeticFiles = ['src/**/*.{ts,tsx}'];
export const noClientArithmeticIgnores = ['src/format/**', 'src/api/generated/**'];
