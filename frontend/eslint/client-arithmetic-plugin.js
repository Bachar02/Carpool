// Local ESLint plugin for the "no client-side business arithmetic" rule set (plan §7).
// Used by eslint/no-client-arithmetic.js; tested with RuleTester in client-arithmetic-plugin.test.ts.
//
// - api-value-operators: an API value field must not be an operand of `+`, `<`, `>`, `<=`, `>=`,
//   even when wrapped in `as`, `satisfies`, `!`, `<T>x`, optional chaining, `??`, `||`, `&&`,
//   a conditional or a sequence (review Q-90, Q-100). Parentheses leave no node in ESTree.
// - no-global-object-alias: `globalThis`, `window` and `self` may only be used as the object of a
//   member access (`window.location`). Aliasing them (`const g = globalThis; g.Math...`) or
//   passing them around (`Reflect.get(window, 'Math')`) would bypass no-restricted-properties
//   (review Q-100).

/** Property and variable names that carry backend decimal strings or numeric results. */
export const API_VALUE_FIELDS = [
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
const API_VALUE_FIELD_SET = new Set(API_VALUE_FIELDS);

export const GLOBAL_OBJECT_NAMES = ['globalThis', 'window', 'self'];

/**
 * Minimal structural view of an ESTree / typescript-estree node. Only the members read here.
 * @typedef {{
 *   type: string,
 *   name?: string,
 *   value?: unknown,
 *   computed?: boolean,
 *   operator?: string,
 *   property?: LooseNode,
 *   object?: LooseNode,
 *   expression?: LooseNode,
 *   expressions?: LooseNode[],
 *   left?: LooseNode,
 *   right?: LooseNode,
 *   consequent?: LooseNode,
 *   alternate?: LooseNode,
 *   quasis?: { value: { cooked: string | null } }[],
 *   parent?: LooseNode,
 * }} LooseNode
 */

/** Wrapper node types that do not change which value is used. */
const TRANSPARENT_WRAPPERS = new Set([
  'TSAsExpression',
  'TSSatisfiesExpression',
  'TSNonNullExpression',
  'TSTypeAssertion',
  'TSInstantiationExpression',
  'ChainExpression',
  'ParenthesizedExpression', // only produced by parsers configured to preserve parentheses
]);

/**
 * Returns the leaf expressions an operand may evaluate to.
 * @param {LooseNode | undefined} node
 * @returns {LooseNode[]}
 */
export function operandLeaves(node) {
  if (node === undefined) return [];
  if (TRANSPARENT_WRAPPERS.has(node.type)) return operandLeaves(node.expression);
  if (node.type === 'LogicalExpression') {
    return [...operandLeaves(node.left), ...operandLeaves(node.right)];
  }
  if (node.type === 'ConditionalExpression') {
    return [...operandLeaves(node.consequent), ...operandLeaves(node.alternate)];
  }
  if (node.type === 'SequenceExpression') {
    return operandLeaves(node.expressions?.at(-1));
  }
  return [node];
}

/**
 * The field name read by a leaf, if it is an identifier or a (static) member access.
 * @param {LooseNode} leaf
 * @returns {string | undefined}
 */
function fieldName(leaf) {
  if (leaf.type === 'Identifier') return leaf.name;
  if (leaf.type !== 'MemberExpression' || leaf.property === undefined) return undefined;
  const { property } = leaf;
  if (leaf.computed !== true) return property.type === 'Identifier' ? property.name : undefined;
  if (property.type === 'Literal' && typeof property.value === 'string') return property.value;
  if (property.type === 'TemplateLiteral' && property.expressions?.length === 0) {
    return property.quasis?.[0]?.value.cooked ?? undefined;
  }
  return undefined;
}

/** @param {LooseNode | undefined} node @returns {string | undefined} */
function apiFieldIn(node) {
  return operandLeaves(node)
    .map(fieldName)
    .find((name) => name !== undefined && API_VALUE_FIELD_SET.has(name));
}

const ADDITION = new Set(['+']);
const RELATIONAL = new Set(['<', '>', '<=', '>=']);

/** @type {import('eslint').Rule.RuleModule} */
const apiValueOperators = {
  meta: {
    type: 'problem',
    docs: { description: 'Forbid `+` and relational operators on API value fields (plan §7).' },
    schema: [],
    messages: {
      addition:
        'Do not add API value fields ("{{field}}"), even as strings; use src/format/ and ICU messages (plan §7).',
      relational:
        'Do not compare API value fields ("{{field}}"): decimal strings compare lexicographically. ' +
        'Use backend fields such as comparison.position and the order of returned rows.',
    },
  },
  create(context) {
    return {
      /** @param {import('estree').BinaryExpression} estreeNode */
      BinaryExpression(estreeNode) {
        const node = /** @type {LooseNode} */ (/** @type {unknown} */ (estreeNode));
        const operator = node.operator ?? '';
        const messageId = ADDITION.has(operator)
          ? 'addition'
          : RELATIONAL.has(operator)
            ? 'relational'
            : undefined;
        if (messageId === undefined) return;
        const field = apiFieldIn(node.left) ?? apiFieldIn(node.right);
        if (field !== undefined) context.report({ node: estreeNode, messageId, data: { field } });
      },
    };
  },
};

/** @type {import('eslint').Rule.RuleModule} */
const noGlobalObjectAlias = {
  meta: {
    type: 'problem',
    docs: { description: 'Allow the global object only as the object of a member access.' },
    schema: [],
    messages: {
      alias:
        '"{{name}}" may only be used as `{{name}}.member`: aliasing or passing the global object ' +
        'bypasses the restricted-globals rules (plan §7).',
    },
  },
  create(context) {
    return {
      /** @param {import('estree').Program} program */
      'Program:exit'(program) {
        const globalScope = context.sourceCode.getScope(program);
        // References to the real global object: either resolved to a configured/built-in global
        // (a global-scope variable with no declarations) or left unresolved ("through").
        const references = [
          ...globalScope.through.filter(
            (reference) =>
              'name' in reference.identifier &&
              GLOBAL_OBJECT_NAMES.includes(reference.identifier.name),
          ),
          ...GLOBAL_OBJECT_NAMES.flatMap((name) => {
            const variable = globalScope.set.get(name);
            return variable !== undefined && variable.defs.length === 0 ? variable.references : [];
          }),
        ];
        for (const reference of new Set(references)) {
          const { identifier } = reference;
          if (!('name' in identifier)) continue;
          const parent = /** @type {LooseNode | undefined} */ (
            /** @type {{ parent?: unknown }} */ (identifier).parent
          );
          const isMemberObject =
            parent?.type === 'MemberExpression' &&
            /** @type {unknown} */ (parent.object) === /** @type {unknown} */ (identifier);
          if (!isMemberObject) {
            context.report({
              node: identifier,
              messageId: 'alias',
              data: { name: identifier.name },
            });
          }
        }
      },
    };
  },
};

/** @type {import('eslint').ESLint.Plugin} */
export const clientArithmeticPlugin = {
  meta: { name: 'client-arithmetic' },
  rules: {
    'api-value-operators': apiValueOperators,
    'no-global-object-alias': noGlobalObjectAlias,
  },
};
