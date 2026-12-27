// axe-core in jsdom (accessibility audit M4a). jsdom has no layout engine and no rendering, so the
// rules that need geometry or painted colours cannot give a reliable result here; they are turned
// off below and checked in a real browser instead (docs/reviews/M4a-accessibility-audit.md).
import axe from 'axe-core';

/** WCAG 2.0 / 2.1 A and AA rules, plus axe best practices (landmarks, headings, duplicate names). */
const TAGS = ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'best-practice'];

/**
 * Rules that cannot work in jsdom:
 * - color-contrast, link-in-text-block: need computed, painted colours and element geometry;
 * - target-size: needs element geometry (and is WCAG 2.2);
 * - scrollable-region-focusable: needs real scroll sizes (jsdom reports 0 for every element).
 */
export const JSDOM_DISABLED_RULES: readonly string[] = [
  'color-contrast',
  'link-in-text-block',
  'target-size',
  'scrollable-region-focusable',
];

export interface AxeFinding {
  id: string;
  impact: string | null | undefined;
  help: string;
  targets: string[];
}

/** Runs axe on the whole document (so `lang`, `dir` and the title are checked too). */
export async function axeFindings(context: Element | Document = document): Promise<AxeFinding[]> {
  const results = await axe.run(context, {
    runOnly: { type: 'tag', values: TAGS },
    rules: Object.fromEntries(JSDOM_DISABLED_RULES.map((rule) => [rule, { enabled: false }])),
    resultTypes: ['violations'],
  });
  return results.violations.map((violation) => ({
    id: violation.id,
    impact: violation.impact,
    help: violation.help,
    targets: violation.nodes.map((node) => node.target.join(' ')),
  }));
}
