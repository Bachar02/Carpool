/** Small DOM helpers for focus management (no layout arithmetic). */
import { flushSync } from 'react-dom';

/** Scrolls an element into view where the engine supports it (jsdom does not). */
export function scrollIntoViewIfSupported(element: Element, options: ScrollIntoViewOptions): void {
  if ('scrollIntoView' in element) element.scrollIntoView(options);
}

/** True when the user asked the system to reduce motion. */
export function prefersReducedMotion(): boolean {
  return (
    typeof window.matchMedia === 'function' &&
    window.matchMedia('(prefers-reduced-motion: reduce)').matches
  );
}

/**
 * Applies a state update synchronously, then moves focus to the element with `id` (when it exists
 * and is enabled). For actions that remove or replace the control the user activated, so that focus
 * is not lost to the page (WCAG 2.4.3). Call from event handlers only.
 */
export function updateThenFocus(update: () => void, id: string): void {
  flushSync(update);
  const target = document.getElementById(id);
  if (target !== null && !target.matches(':disabled')) target.focus();
}
