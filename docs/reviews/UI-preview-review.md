# UI preview review (Agent 5)

Reviewer: Agent 5 (Quality / Reliability / Security). Date: 2026-12-04. Branch: `ui/evaluation-flow`.
Scope: commits `bd99947` (plan, spec §13.2 item 3) and `51b689d` (evaluation UI: `frontend/src/features/**`,
`frontend/src/ui/**`, `frontend/src/format/{date,names}.ts`, `en.json`, `styles.css`, `App.tsx`).
Rules checked: `docs/plans/UI-preview-plan.md` §2, `docs/domain/calculation-spec.md` §10, §11.2 and §13.2 item 3,
ADR-0007 and ADR-0009 (CSP), CLAUDE.md §4, §5, §6 and §16.

## Verdict

**Plan §4 acceptance criterion 4 (no open Critical or High finding) is met.** There are no Critical and no High
findings. Four Medium findings (U-01 to U-04) should be fixed before the pre-M3 review. They are a copy
terminology defect and three WCAG 2.x AA gaps. None of them affects calculation authority, the contract or the
plug-in hybrid safeguard.

The calculation boundary holds. I found no arithmetic, rounding, totalling, unit conversion or numeric
comparison of business values in the UI. The plug-in hybrid safeguard withheld the label for all three positions
against the live backend, and the label did not leak through any other channel I checked.

## How it was checked

- **Code reading.** I read every file in scope. I grepped `src/` for `style=`, `dangerouslySetInnerHTML`, storage,
  `document.title`, `location`, `Math`, `Number`, `parse*`, `toFixed`, `reduce`, `sort`, `localeCompare`,
  `new Date`, `± 1` and `.position`. I also read the backend validator (`backend/src/carpool_eval/api/validation.py`
  and `domain/validation.py`) to list every pointer the server can emit.
- **Live browser run.** I used Chrome through playwright-core against uvicorn behind Vite (`127.0.0.1:5173`).
  The scripts and screenshots are outside the repo, in the session scratchpad:
  `C:\Users\bacha\AppData\Local\Temp\claude\s\661764787832\scratchpad\review\` (`review.mjs`, `probe.mjs`,
  `obscured.mjs`, `contrast.mjs`, `review-log.json`, `r-*.png`).
  - axe-core 4 was installed in the scratchpad, not in the project.
  - Backend failures were simulated with route interception. The servers were not stopped.
- **Review tests.** I added `frontend/src/features/evaluation/reviewUiPreview.test.tsx` (41 passing tests and 1
  `it.fails` for the confirmed defect U-01).
- **Gate.** `npm run check` exits 0: typecheck, lint, 19 test files with 421 passed and 1 expected fail,
  `gen:api --check`, build and `check:dist`. `npm run format:check` is clean.

## Findings

| ID | Severity | Title |
|---|---|---|
| U-01 | Medium | Hero copy presents the estimate as the ride's "running cost" / what it "really costs to run" |
| U-02 | Medium | No visible focus on text inputs and selects in forced-colors (high-contrast) mode |
| U-03 | Medium | Focused fields can be hidden under the sticky header (WCAG 2.2 SC 2.4.11) |
| U-04 | Medium | Input and select borders have 1.66:1 (light) and 1.79:1 (dark) non-text contrast (SC 1.4.11) |
| U-05 | Low | 9 px horizontal overflow at 320 CSS px once results are shown (SC 1.4.10) |
| U-06 | Low | "cost-sharing contribution range" differs from the approved wording "fuel-sharing" (PO to confirm) |
| U-07 | Low | The sign of `difference_from_point` stays visible in the breakdown when the safeguard withholds the label |
| U-08 | Low | Duplicate accessible names: two "Advertised price" regions, two "Currency" selects |
| U-09 | Low | Occupant options 2–8 are a client copy of rule L10; nothing checks them against `bounds` |
| U-10 | Low | A rejected consumption value gets a generic message; the hint shows the typical range, not the accepted range |
| U-11 | Low | Live regions are created at the moment they get content, so the first update may not be announced |
| U-12 | Low | Footer privacy promise is a product/privacy commitment and needs PO approval |
| U-13 | Info | The client's required pre-check differs slightly from the server and holds back other server errors |
| U-14 | Info | Verified behaviour (no defect) |
| U-15 | Info | Assessment of the existing test suite and the review tests added |

### U-01 — Medium — Copy calls trip expenses the "running cost" and suggests exactness

**Evidence.** `frontend/src/i18n/messages/en.json`:

- `app.tagline` reads "Know what a shared ride **really costs to run**."
- `app.description` reads "You get an estimate of the **running cost**, …"

The estimate covers fuel or energy plus the listed trip expenses only. It explicitly excludes vehicle operating
costs (limitation `excludes_vehicle_operating_costs`, and the empty-state copy "What it does not cover").

- CLAUDE.md §5 requires "estimated trip expenses" and "estimated vehicle operating cost" to stay distinguishable.
  "Running cost" is the everyday word for operating cost.
- "Really costs" conflicts with non-negotiable rule 12 (never present estimates as exact).
- The copy also undermines the neutral framing of an `above_range` result: a driver who asks more than the
  "real running cost" reads as overcharging, which §10.3 forbids implying.

**Reproduction.** Open the app; the H1 and lead paragraph show the copy (see `r-1440-result.png`). The review
test `U-01: hero copy does not present trip expenses as running/operating cost` is marked `it.fails` and
currently fails as expected.

**Fix.** Use wording such as "See what a shared ride's fuel and trip expenses come to." and "You get an estimate of
the fuel or energy cost and trip expenses, …". Then remove `.fails` from the review test.

### U-02 — Medium — Focus invisible in forced-colors mode for text inputs and selects

**Evidence.**

- `styles.css:653`: `.input:focus { outline: none; }`. The only indicator is `.input-shell:focus-within`, which
  changes the border colour and adds a `box-shadow` (`styles.css:621`).
- `styles.css:680`: `.select:focus-visible { outline: none; … box-shadow … }`.
- In forced-colors mode the browser removes `box-shadow` and overrides `border-color`. The `@media (forced-colors:
  active)` block (`styles.css:1755`) only covers the radio cards and the zone bar.

**Reproduction.** Run Playwright with `forcedColors: 'active'` and Tab into Distance. The computed shell border is
`rgb(0,0,0)` with focus and without, the shadow is `none`, and the input outline is `none`. Compare
`r-forced-focus-input2.png` with `r-forced-nofocus-input.png`: only the text caret differs. This fails SC 2.4.7
for Windows High Contrast users.

**Fix.** Use a transparent outline that forced colors repaints. For example, `.input-shell:focus-within { outline:
2px solid transparent; outline-offset: 2px }` and the same on `.select:focus-visible` instead of `outline: none`.
Alternatively, add `outline: 2px solid Highlight` for both inside the forced-colors block.

### U-03 — Medium — Focus obscured by the sticky header

**Evidence.**

- `.site-header` is `position: sticky` (`styles.css:182`).
- No `scroll-padding-block-start` is set on the root. Only `.results__heading` has a `scroll-margin`
  (`styles.css:1086`).

**Reproduction.** At 390×844, focus the submit button and press Shift+Tab repeatedly. `#field-consumptionValue`
(top 1, bottom 47) and `#field-consumptionUnit` (top 0, bottom 48) end up entirely under the header, whose bottom
edge is at 65. Several other controls are partly covered, also at 1440 px. Script: `obscured.mjs`. This fails
WCAG 2.2 SC 2.4.11 (AA).

**Fix.** Add `html { scroll-padding-block-start: calc(4rem + var(--space-4)); }`, sized to the header height.

### U-04 — Medium — Input and select boundaries below 3:1

**Evidence.** The field boundary uses `--border-strong` on `--surface`:

| Theme | Border | Surface | Ratio |
|---|---|---|---|
| Light | `#c3c9d3` | `#ffffff` | 1.66:1 |
| Dark | `#38435c` | `#121826` | 1.79:1 |

The text inputs have no other visual indicator: same background as the card, no underline. SC 1.4.11 asks for
3:1 for the visual information needed to identify a component. axe does not test non-text contrast, so it did
not report this.

**Fix.** Raise `--border-strong` for field outlines to at least 3:1:

- Light: for example `#8a93a3`, which gives 3.10:1 on white.
- Dark: for example `#6b7690`, which gives 3.90:1 on `#121826`.

Alternatively, use a separate `--field-border` token so that decorative borders stay soft.

All text token pairs I computed pass AA. The lowest is `--text-subtle` on `--surface-sunken` at 4.68:1 (light)
and 5.34:1 (dark). `--accent-contrast` on `--accent` is 7.29:1 (light) and 7.08:1 (dark). The focus ring colour
is 7.29:1 (light) and 8.43:1 (dark).

### U-05 — Low — Reflow at 320 CSS px

**Evidence.** At 320×640, after a result is shown:

- `document.documentElement.scrollWidth` is 329.
- `.workspace__form`, `.workspace__results` and `.results-panel` are 313 px wide, starting 16 px in.

Before the submission there is no overflow. At 390 px, at 640 px (200 % zoom of 1280) and in RTL there is no
overflow either. One grid track's min-content (probably the occupancy table or a breakdown step line) widens the
single-column grid.

**Fix.** Set `min-inline-size: 0` on the grid items, and allow `overflow-wrap: anywhere` on breakdown and table
cells, or wrap the table in an `overflow-x: auto` container.

### U-06 — Low — "cost-sharing" versus the approved "fuel-sharing" wording

**Evidence.** The `comparison.position.*` messages say "…the estimated **cost-sharing** contribution range". Spec
§10.3 gives the approved style as "This offer is above the estimated **fuel-sharing** contribution range."

**Assessment.** The change stays within the approved style: neutral, factual, about the offer and the estimate,
with no judgemental words. It is arguably more accurate, because the range includes tolls, parking and ferries,
which "fuel-sharing" would misdescribe. Two caveats:

- "Cost-sharing" can be read as including vehicle costs. This is mitigated, because exclusions always sit next to
  an `above_range` result.
- User-facing pricing semantics belong to the product owner (CLAUDE.md §10). This is a deliberate deviation from
  an approved string, so it needs PO confirmation, not an Agent 2 decision.

**Fix.** The PO confirms "cost-sharing", or picks "trip-cost-sharing" or "fuel-sharing". Record the choice in
spec §10.3.

### U-07 — Low — `difference_from_point` gives a direction when the label is withheld

**Evidence.** `CalculationDetails.tsx:243` always shows `comparison.difference_from_point`. In the live plug-in
hybrid run with an advertised price of 0.10, the breakdown shows "Advertised price minus this contribution:
−€1.25". The comparison card correctly shows no label.

D4 allows the value in the breakdown, and the advertised price and the range are shown side by side anyway, so
this is not a label. Still, a signed "minus" figure is the one directional cue left. It sits in the case where the
PO judged the estimate probably too low (Q-80).

**Fix.** Either hide the row while `official_rating_below_typical_range` is present, or record that the PO accepts
it as part of the Q-80 decision.

### U-08 — Low — Duplicate accessible names

**Evidence.**

- **Regions.** axe `landmark-unique` (moderate) fires on all result states. The form section "6 Advertised price"
  and the result card "Advertised price" are both `<section aria-labelledby>` regions with the same name. The form
  also has six named regions, which adds landmark noise.
- **Selects.** Both currency selects are named "Currency". The advertised-price select uses a visually hidden
  label (`form.advertised.currency`).

**Fix.**

- Rename the result card's accessible name, for example to "Comparison with the advertised price".
- Consider `<div role="group">` or a plain `<fieldset>` for the form sections instead of region landmarks.
- Label the second select "Advertised price currency". The `field.advertisedCurrency` message already exists.

### U-09 — Low — Occupant options duplicate rule L10

**Evidence.** `formState.ts` `OCCUPANT_OPTIONS` hard-codes 2–8. The reference data already sends
`bounds.occupant_count_min` / `occupant_count_max` (2 and 8).

Plan §2 allows no client copy of server rules beyond the empty-field check. The literal list is a reasonable way
to avoid computing `occupants − 1`, and the README documents it, but a later bounds change would silently diverge.

**Fix.** Add a test asserting that the first and last option equal the reference bounds. Long-term, the contract
could list allowed counts with their passenger counts.

### U-10 — Low — Consumption range errors do not say what is accepted

**Evidence.**

- The server never sends `params` on field errors (`responses.py:248`), so `value_out_of_range` always shows
  "This value is outside the accepted range."
- The consumption hint shows the *typical* range ("Typical cars use 2.00–25.00 L/100 km"). A user may think 1.5
  is rejected, when it is accepted with a warning. The accepted range (`hard_min` / `hard_max`, already in the
  reference data) is never shown.
- The distance hint always states the maximum in km, even when the selected unit is mi.

**Fix.** On a consumption `value_out_of_range` error, show the reference's `hard_min`–`hard_max` for the selected
unit; this is a lookup, not a calculation. Make the distance hint say "20,000 km (any unit is converted by the
service)", or similar.

### U-11 — Low — Conditionally created live regions

**Evidence.**

- `EvaluationForm.tsx`: the passenger-count hint `<span aria-live="polite">` is only mounted after the first
  occupant choice.
- `EvaluationPage.tsx`: `.results__progress role="status"` is mounted together with its text.

Some screen readers do not announce content inserted at the same moment as the live region itself.

Focus handling covers success and 422, and the failure alert uses `role="alert"`, which announces reliably, so the
impact is small.

**Fix.** Keep an always-mounted, empty live container and change only its text.

### U-12 — Low — Footer privacy statement

**Evidence.** `app.footer.privacy` reads "Nothing you enter is stored. No accounts, no tracking."

This is true of the current frontend: no storage, cookies or third-party requests were observed. The backend logs
only pointers and codes (ADR-0005). However, it is a user-facing privacy commitment. Privacy decisions belong to
the PO (CLAUDE.md §10), and the statement must stay true after M5 hosting (access logs, IPs) and M2 providers
(routing requests leave the system).

**Fix.** The PO approves the wording, or it is softened to "This app does not save your inputs or use tracking."
Add it to the deployment checklist.

### U-13 — Info — Required pre-check versus the server

- A whitespace-only required value is trimmed to empty and reported as `required`. The server would say
  `invalid_decimal`. Both are correct for the user, and this is tested in the review file.
- `"0"`, `"6,5"` and inner spaces are sent as typed and rejected by the server, as intended.
- When any field is empty, no request is sent, so server errors on other fields appear only after a second submit.
  This is acceptable and consistent with plan §2.

### U-14 — Info — Verified behaviour (no defect)

**Calculation authority.**

- No `Math`, `Number`, `parse*`, arithmetic, `reduce` or `sort` in feature code.
- `new Date` appears only in `format/date.ts`, for round-trip validation and display.
- The equality checks are on identities, not business values: the current occupancy row and the energy-unit
  string.
- The expense-row limit is an equality check on the row count against `bounds`.
- Row numbers and passenger counts are literal lookups.
- There is no CSS `calc` involving values.
- The canary review test (deliberately inconsistent response) shows the response strings verbatim and the
  backend's position.
- `difference_from_point` is shown only inside `<details>`.

**Contract.**

- The request contains exactly the contract members, with strings trimmed and `occupant_count` sent as a JSON
  integer.
- All sources are `{kind:'user_entered'}`.
- Empty optional members are omitted. There is no `null` and no `""`.
- Expenses always use the energy-price currency, and the advertised currency defaults to it.
- Every pointer in the X-fixtures maps to a field, except `/notes`, which appears in the summary as "Other".
- Source, `provider_id`, root and expense-subfield pointers also map. The `/additional_expenses` error opens the
  collapsed panel.

**Live 422 mapping.** Each case gave the correct field and message, `aria-invalid` with `aria-describedby`,
focus on the summary, a summary link that focuses the field, and inputs kept:

- comma decimal;
- distance 30000;
- distance 0;
- `0` in km/L;
- observed date in 2030;
- advertised price with three decimals;
- negative price;
- mismatched units injected via interception (both unit selects flagged);
- an unknown member and a provider field injected (summary shows "Other" and "Distance").

**Failure paths.**

- Backend unreachable: alert with retry, and inputs kept.
- 500 with HTML/script in `title` and `detail`: a generic message is shown, and the injected text is not present
  in the DOM.
- 429: rate-limited message.
- Timeout: the alert appears after 15.2 s. The previous result stays visible, marked "Inputs changed" because
  the form had changed.
- Double click plus Enter during a slow request: one request only. The button shows "Calculating…" with
  `aria-disabled`.
- The outdated marker appears after an edit and clears when the edit is reverted.

**Comparison semantics.**

- `above_range` shows the exclusions list and the confidence level.
- Zero energy price shows the "covers only the other trip expenses" note.
- `not_comparable` names both currencies and converts nothing.
- `not_requested` invites the user to add a price.
- Plug-in hybrid safeguard, live, for positions below, within and above:
  - no label;
  - no zone scale;
  - no `aria-current` in the card;
  - document title unchanged;
  - exclusions, confidence and the `official_rating_may_understate` note are shown.
- The only `aria-current` is the occupancy row.
- Note on the leak check: the review log's `leaks` field lists "below the" and "above the" for every plug-in
  hybrid case. These are false positives from the explanatory text itself ("below the typical range", "not
  labelled as below, within or above").
- Copy scan: no judgemental or "profit" wording in any message (review test).

**Security and privacy.**

- No `dangerouslySetInnerHTML`.
- No localStorage, sessionStorage or cookies.
- The URL never changes.
- Network log: same-origin only (`/`, `/api/v1/reference` twice in dev StrictMode, the icon,
  `POST /api/v1/evaluations`).
- No console errors.
- No React `style` props. The built `dist/index.html` has no inline script or style, so it is compatible with
  ADR-0007 `default-src 'self'`. The empty `style=""` attributes seen in one run came from Playwright's forced
  `check()` and are absent on a fresh page.
- `mock_error.message` is rendered as text, and only in mock mode.

**Layout and motion.**

- Checked at 390 and 1440, light and dark, at 200 % zoom (640 CSS px) and in RTL (`dir=rtl` at 390 and 1440): no
  overflow, and axe shows only U-08.
- Reduced motion: animations and transitions are clamped to 0.01 ms, and the scroll to the results heading uses
  `auto`.
- No touch target under 24×24 px.
- Keyboard-only journey: logical tab order, radio groups use arrow keys, Enter submits, and focus lands on
  "Your estimate".

### U-15 — Info — Tests

**Existing tests.** Agent 2's suite (380 tests) is meaningful:

- the safeguard is tested at the function level for every position and across all fixtures, and in the DOM for
  E24;
- the request is tested against the fixture requests;
- outcomes and focus are tested on the page;
- every code has a message;
- the copy is checked for banned words.

Client arithmetic is mainly guarded by the lint rule set, which also applies to tests.

**Gaps closed by `reviewUiPreview.test.tsx`.**

- A recomputation canary with inconsistent numbers.
- `difference_from_point` shown only in the breakdown.
- The safeguard rendered in the DOM for below and within too, with no zone, no `aria-current` and no
  position-bearing `aria-label` or `title`, including when the warning is not first.
- Pointer coverage for every X-fixture plus the source, root and expense-subfield pointers.
- The exact request member set, integer occupancy, inner text kept as typed, whitespace-only behaviour, omitted
  optionals and the expense and advertised currency.
- An `it.fails` for the confirmed defect U-01.

The layout and accessibility findings (U-02 to U-05) cannot be detected in jsdom. A Playwright smoke test in CI
(M4) would cover them.

## Recommended order

1. U-01: copy.
2. U-03 and U-02: two CSS rules.
3. U-04: token change.
4. U-06 and U-07: PO decisions, at the pre-M3 review together with Q-45 and Q-80 to Q-83.
5. The remaining Low items, in M4.
