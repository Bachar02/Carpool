/** Small DOM helpers for focus management (no layout arithmetic). */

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
