# M4a accessibility audit (WCAG 2.1 AA)

Date: 2026-12-10. Scope: the whole web app (journey, vehicle, price, results, route-adjusted panel)
in English, French and Arabic. Started by Agent 5 (Quality), finished by the technical lead after
that run was stopped on 2026-12-09.

## Method

| Check | How | Where |
|---|---|---|
| Automated rules (WCAG 2.0/2.1 A and AA + axe best practices) | axe-core 4.14.1 in jsdom, 11 app states including every failure and fallback path | `frontend/src/a11y.test.tsx` (runs in CI) |
| Keyboard-only use and focus order | 7 scenarios: tab order follows the journey, comboboxes with arrows/Enter/Escape, focus after every action that removes its control, error summary, retries | `frontend/src/keyboard.test.tsx` (runs in CI) |
| Rules jsdom cannot evaluate (contrast, target size, scrollable regions), RTL mirroring, reflow | axe-core 4.14.1 in real Firefox and WebKit (Playwright), light and dark schemes, 1280 px and 375 px, en/fr/ar, results below/within/above the range: 18 runs and 42 audited states per browser. Synthetic API responses only; no provider was called. | local script, not in the repository |

Not done: testing with real screen readers (NVDA, VoiceOver, TalkBack) and with people with
disabilities. The automated and scripted checks cannot replace either.

## Results

Final run, both browsers: **0 axe violations**, no horizontal overflow at 375 px, map controls and
the below/within/above range bar mirrored in Arabic, all keyboard scenarios pass.

| ID | Finding | Severity | Outcome |
|---|---|---|---|
| A11Y-01 | Focus was lost to the page when a control removed itself (retry buttons, "use this price", "use my own figure", add/remove expense, switching to manual vehicle entry). WCAG 2.4.3 | Medium | Fixed: focus moves to the field the action opened, or to the section heading (`ui/dom.ts`, `lookup/LookupStatus.tsx`) |
| A11Y-02 | "No matching place" was announced by a live region created together with its text, which screen readers may not read. WCAG 4.1.3 | Medium | Fixed: announced by the always-mounted status region |
| A11Y-03 | The map was two nested regions with the same name (our wrapper and MapLibre's canvas). axe `landmark-unique` | Low | Fixed: the wrapper has no role; the canvas is the labelled, focusable region |
| A11Y-04 | Unselected route cards had a 1.32:1 boundary and an invisible radio, so they barely read as selectable. WCAG 1.4.11 | Low | Fixed: control border token, at least 3.78:1 in both schemes |
| A11Y-05 | axe could not decide contrast for text on gradients (hero, result headline) | Information | Measured directly: hero text at least 10:1; headline at least 5.98:1 against the gradient's strongest colour, in both schemes |
| A11Y-06 | Road-mix and speed bar segments are 2.4 to 2.7:1 against the card | Information | Accepted: every segment has a text legend with its share, so colour is not the only carrier |

## Found on the way (reliability, not accessibility)

| ID | Finding | Severity | Outcome |
|---|---|---|---|
| REL-01 | A malformed 200 response from `/v1/evaluations` crashes rendering and leaves a blank page: no top-level error boundary and no runtime check of response shapes. The backend is same-origin and authoritative, so this needs a backend defect or a proxy fault to happen. | Low | Open, scheduled for M5 hardening |
| REL-02 | When the energy price's currency is not in the reference currency list, the advertised-price currency select shows "Currency…" while that currency is submitted. Not reachable with the real backend today (156 currencies, every price currency included); seen only with synthetic test data. | Low | Open, scheduled for M5 hardening |

## Limitations

- French and Arabic texts have not been reviewed by a native speaker.
- Contrast was checked on the states the scripts reach; the same tokens cover the rest.
- Target size is a WCAG 2.2 criterion and is outside this AA 2.1 audit.
