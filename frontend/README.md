# Frontend (web client)

**Owner:** Agent 2. **Status: route-first milestone (`docs/product/route-first-direction.md`).**
A mobile-first landing with From / To search, routes on a map, vehicle and energy-price lookups,
then the evaluation and its full explanation, all against the real backend. Manual entry of
distance, consumption and price remains as a secondary path. Types are generated from both
contracts (`openapi.yaml`, `lookups.openapi.yaml`).

Stack (ADR-0002): React + TypeScript (strict) + Vite, FormatJS `react-intl`, Vitest + Testing
Library, ESLint + Prettier. Installable PWA metadata (no service worker in M1).

## Setup

Requires Node.js 22 (developed with 22.18) and npm.

```sh
cd frontend
npm ci
npm run dev        # http://127.0.0.1:5173; /api is proxied to the backend on 127.0.0.1:8000
npm run dev:mock   # same, but the client replays contract fixtures (no backend needed)
```

To use the app locally, start the backend first (`cd backend && uv run python -m carpool_eval`,
see the root README), then `npm run dev` and open http://127.0.0.1:5173. Without the backend the
page shows "Can't reach the evaluation service" with a retry button.

## Scripts and quality gates

| Command                           | Purpose                                                                                                                                                                                       |
| --------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `npm run typecheck`               | `tsc -b` over app, test and tooling configs                                                                                                                                                   |
| `npm run lint`                    | ESLint (type-checked, zero warnings allowed), includes the no-client-arithmetic rules                                                                                                         |
| `npm test`                        | Vitest, single run (`npm run test:watch` for watch mode)                                                                                                                                      |
| `npm run gen:api`                 | Regenerates `src/api/generated/{schema,lookups}.ts` from `../contracts/`                                                                                                                      |
| `npm run gen:api -- --check`      | **Drift check**: exits 1 if the committed file differs from a fresh generation; writes nothing. `npm run gen:api:check` is an identical alias.                                                |
| `npm run build`                   | Typecheck, then production build to `dist/` (fails if `VITE_API_MODE=mock`, in any mode)                                                                                                      |
| `npm run check:dist`              | Scans `dist/` for mock/fixture markers (`MOCK:`, `mock_router`, `"synthetic"`, ...); exits 1 if found                                                                                         |
| **`npm run check`**               | **Runs every gate in sequence: `typecheck`, `lint`, `test`, `gen:api -- --check`, `build`, `check:dist`.** Stops at the first failure. Use it before every commit until CI exists (ADR-0008). |
| `npm run format` / `format:check` | Prettier                                                                                                                                                                                      |
| `npm audit --omit=dev`            | Runtime dependency advisories                                                                                                                                                                 |

The quality gates from `docs/engineering/testing-and-integration.md` §3 are: `typecheck`, `lint`,
`test`, `gen:api -- --check`, `audit --omit=dev`. `npm run check` runs all of them except
`npm audit` (which needs the network) in one command; run `npm audit --omit=dev` separately.

## Layout

```
src/
  api/
    generated/schema.ts         GENERATED from contracts/openapi.yaml - never edit by hand
    types.ts                    Contract type aliases, EvaluationApi interface, outcome unions
    client.ts                   fetch implementation (same-origin /api, timeout, problem+json)
    problem.ts                  problem+json parsing (forward compatible with new codes)
    mock/mockEvaluationApi.ts   MOCK implementation replaying contract fixtures
    index.ts                    createEvaluationApi(): picks http or mock from VITE_API_MODE
  features/evaluation/
    EvaluationPage.tsx          Orchestration: reference load, form state, submit, outcomes, focus
    ExampleEstimate.tsx         Labelled example on the start screen, replayed from a contract fixture
    states.tsx                  Loading skeletons, reference failure, submission alerts
    form/                       formState (strings as typed), buildRequest (contract request +
                                empty-required check), fields (RFC 6901 pointer -> field), controls,
                                ErrorSummary, EvaluationForm
    presentation/               comparisonPresentation (presentation rule), messageIds (contract
                                code -> message id), NoteText, useFormat (src/format/ + <bdi>)
    results/                    ResultsView sections, Receipt, ComparisonCard, PriceScale,
                                CalculationDetails
  format/                       The ONLY place that formats numbers and dates (exact Intl formatting)
  i18n/                         Locale resolution, text direction, ICU message catalogues
  ui/                           AppShell (header, footer, brand mark), ErrorBoundary, focus helpers
  test/                         Test helpers: contract fixtures, fake EvaluationApi, render with intl
  App.tsx, main.tsx, styles.css App root and the visual system (plain CSS, logical properties)
eslint/no-client-arithmetic.js  Plan §7 lint rules (+ test proving they reject violations)
eslint/client-arithmetic-plugin.js  Local rules: api-value-operators, no-global-object-alias (+ RuleTester)
scripts/gen-api.mjs             Type generation and drift check
scripts/check-dist.mjs          Build-output scan for mock/fixture markers
tooling/api-mode.ts             VITE_API_MODE resolution and the no-mock-in-builds rule
public/manifest.webmanifest     PWA manifest; icons/placeholder-*.svg hold an interim mark (final artwork pending)
```

## API boundary

`EvaluationApi` (`src/api/types.ts`) has two methods, `evaluate(request)` and `getReference()`.
Both resolve to a discriminated union and never throw:

| `kind`                | Meaning                                                                                                   |
| --------------------- | --------------------------------------------------------------------------------------------------------- |
| `ok`                  | 200 with the contract body (`result` / `data`); `origin` is `http` or `mock`                              |
| `validation_failed`   | 422 problem+json with `code: validation_failed` and `errors` (evaluate only)                              |
| `problem`             | Any other problem+json (400, 413, 415, 429, 500, ...)                                                     |
| `network_error`       | `reason: timeout` (default 15 s, AbortController) or `network` (fetch rejected)                           |
| `unexpected_response` | Not JSON/problem+json, malformed JSON, or a problem body missing required members (e.g. a proxy 502 page) |
| `mock_error`          | Mock only: no fixture matches the request (always prefixed `MOCK:`)                                       |

The HTTP client calls only the relative, same-origin paths `/api/v1/evaluations` and
`/api/v1/reference` (ADR-0007): no absolute URLs and no CORS anywhere. In development the Vite
proxy forwards `/api/*` to `http://127.0.0.1:8000` **and strips the `/api` prefix**, because the
backend serves `/v1/...` and `/health` at its root. For a 200 body the client checks only that the
parts the page needs are present, so that another service's JSON becomes `unexpected_response`; the
backend's conformance tests check the rest against the contract.

**Unknown error codes (review Q-92).** A newer backend may add problem or field-error codes
(an additive contract change). The client does not discard such a body: an unknown code becomes
`code: 'unrecognized'`, with `received_code` echoed only if it is a plain snake_case token (never
free text). Known field errors in the same 422 are kept unchanged, so the UI can show specific
messages for them and a generic message on the pointer of each unrecognized one. Field-error
`params` that are not a string map are dropped (the error itself is kept). Type-level
exhaustiveness still holds: regenerating the schema with a changed enum fails typecheck in
`problem.ts` until the known-code sets are updated.

### Selecting the implementation (`VITE_API_MODE`)

- `http` (default) - the real backend.
- `mock` - `npm run dev:mock` (or `VITE_API_MODE=mock` in `.env.local`). Only the Vite dev
  server and Vitest may use it. Any other value fails at startup.

**The mock can never be built (review Q-91).** Every `vite build` fails with `VITE_API_MODE=mock`,
whatever the mode (production, staging, mock, development, ...), and there is no opt-in. The rule
lives in `tooling/api-mode.ts` and is tested both as a unit and by running the real Vite config
in five modes. In `http` mode the mock module and its fixtures are eliminated from the bundle, and
`npm run check:dist` scans the output for fixture markers as a second line of defence.

### Mock API (synthetic data)

`createMockEvaluationApi()` loads `contracts/fixtures/evaluations/*.json` with
`import.meta.glob` (Vite `server.fs.allow` grants read access to that one directory) and:

- returns the fixture whose `request` deep-equals the request (JSON semantics: key order ignored,
  `undefined` members dropped as on the wire): 200 fixtures give `ok`, 422 fixtures give
  `validation_failed` with the fixture's errors and a `MOCK`-labelled title;
- returns `mock_error` for an unknown request - it never calculates or invents a result;
- serves `R01` from `getReference()`, with `currencies` filled from `expected_currencies_subset`
  (the real list comes from the backend's ISO 4217 table) and `origin: 'mock'`.

It does not validate: e.g. fixture X12's `3.0` integer case is a server-only strict-mode rule
(review Q-49), and in JavaScript `3.0` and `3` are the same value. **E28 and E29 have identical
requests** and differ only in `evaluated_at`; pass `createMockEvaluationApi({ evaluatedAt })` to
choose one, otherwise the mock reports the ambiguity as a `mock_error`.

## Route-first flow

- **Lookups** (`src/api/lookups.ts`, `LookupApi`) only suggest inputs. Every lookup has loading,
  empty, error and retry states (`features/lookup/`), and none blocks manual entry. A changed
  query aborts the previous request and a late answer is never shown (`useLookup`).
- **Place search:** ARIA combobox, 400 ms debounce, 3 characters minimum, at most one request per
  second from this page, repeated queries answered from memory.
- **Map:** MapLibre GL is loaded lazily, only when there is a route. Style
  `https://tiles.openfreemap.org/styles/liberty`; attribution is always shown. Without WebGL or
  tiles the route cards carry the information.
- **Provenance:** an untouched looked-up distance, consumption or price is sent with
  `source {kind: provider, provider_id, retrieved_at}`; any edit makes it `user_entered`. The
  distance is the route's string, unchanged. A price reference is applied only on request, never
  converted, and drops out when the departure country or energy type changes. No currency is
  pre-selected.
- **No silent relabelling:** a cleared reference restores the previous currency and unit. When a
  reference (applied or cleared) changes the price currency, typed expense amounts are removed with
  a notice; if no currency was chosen, the card says they will be read in the new one. A typed price
  whose unit does not fit a new energy type is removed with a notice, and so is a typed consumption
  (with its basis); units that stay valid are kept. Choosing a currency in the
  currency field relabels the expense rows, as their prefix shows.
- **Reference age:** no age is computed on the client. Every reference shows its observation date
  prominently and says it may be outdated; the evaluation judges staleness.
- **Plug-in hybrids:** no position label when the selected vehicle is a plug-in hybrid, in
  addition to the warning-based rule below.
- **Speed bands and tolls** of the chosen route are sent with the evaluation (`speed_profile`,
  `has_toll`, ADR-0012) and are never sent with a manual distance. Ferries, duration, ascent and
  descent are display only.
- **Rating cycle and phases:** an official rating is sent with its test cycle; the WLTP phase values
  only while the looked-up figure is untouched.
- **Vehicle search** fills make and model only; the version is always chosen by the user.
- **No second estimate:** the experimental route-adjusted panel was removed (ADR-0012, decision 9).
- **`src/format/approx.ts`** is the one place with route arithmetic (hours and minutes, rounded
  distances, bar positions). It is presentation only and never feeds a request. Review changes.
- **Mock mode** has no lookup data: every lookup reports "unavailable", so only the manual path
  can be exercised. The mock also matches evaluation requests exactly.

### Content-Security-Policy (ADR-0010 §4)

The deployed CSP needs, in addition to ADR-0007: `connect-src 'self' https://tiles.openfreemap.org`,
`img-src 'self' data: blob: https://tiles.openfreemap.org` and `worker-src 'self' blob:`. The
MapLibre worker is bundled as a same-origin asset. On 2026-12-27 a full journey with the built app
ran under this policy in desktop Chrome (headless) without a violation. No server in this
repository sends the policy yet.

## Evaluation UI

Presentation rules implemented in `src/features/evaluation/` (all values come from the response
and are formatted by `src/format/`; nothing is computed):

- **Form.** Every input is kept as the typed string and sent trimmed. Empty optional parts
  (`observed_on`, `additional_expenses`, `advertised_price`) are omitted. The only client check is
  that required fields are not empty; it reports the contract's `required` code on the contract
  pointer, so it displays exactly like a server 422. Consumption basis and occupant count have no
  pre-selection (they change the result substantially); energy type (petrol), distance unit (km),
  and the reference's `defaults.cost_sharing_method` are pre-selected and visible.
  Occupant counts 2-8 (including the driver) and the matching passenger counts are literal
  constants (`OCCUPANT_OPTIONS`); a test checks that their ends equal the reference bounds. Expense rows use the energy-price currency and are capped by
  `bounds.max_additional_expenses` (an equality check on the row count).
- **422 mapping.** `fields.ts` maps pointers to fields by prefix; unmapped pointers (e.g.
  `/notes`) and `unrecognized` codes get generic messages in the error summary. Inline errors use
  `aria-invalid` and `aria-describedby`; summary links focus the field.
- **Outcomes.** `ok` (focus moves to the results heading; on narrow screens it is scrolled into
  view), `validation_failed`, `problem` (message per code, retry except for `payload_too_large`),
  `network_error` (timeout vs network), `unexpected_response`, `mock_error` (labelled as mock).
  Inputs are never cleared. A result is marked "Inputs changed" when the form differs from the
  submitted form.
- **Comparison (`comparisonPresentation`).** Position label and a scale from zero that sets the
  offer against the range. The positions are the backend's `comparison.scale`; the drawing is
  hidden from assistive technology because both figures are written below it. `above_range` shows the limitations and the confidence level in the
  card. If `warnings` contains `official_rating_below_typical_range`, no label or marker is shown
  (PO decision Q-80): the advertised price and the range are shown side by side with an
  explanation. For an official rating the card shows the server's note on how the rating was
  treated (corrected, already adjusted, or possibly too low). `energy_price_zero` adds a note that only listed expenses are covered.
  `difference_from_point` appears only in "How this was calculated".
- **Codes.** Every contract code maps to a message through `Record<ContractUnion, id>` tables
  (typecheck fails on a new code); unknown codes from a newer backend get a generic message.
  `presentation/messages.test.ts` also checks that every id used exists and that the catalogue
  contains no judging wording (§10.3).

## Rule: no client-side business arithmetic (plan §7, calculation-spec §9)

The backend is authoritative for every amount, rounding, comparison and unit conversion. The
client only formats backend strings. `eslint/no-client-arithmetic.js` enforces this in every
source file in `src/`, TypeScript and JavaScript (`.ts .tsx .js .jsx .mjs .cjs`), tests included:

- banned globals: `parseFloat`, `parseInt`, `Number`, `Math`, `BigInt`, `isNaN`, `isFinite`;
  typed arrays and `DataView` (`Float64Array`, `Int32Array`, `Uint8Array`, ...); `eval` and
  `Function`. They are also banned through `globalThis.`, `window.` and `self.` (as are
  `Intl` and self-references such as `window.globalThis`);
- the global object itself (`globalThis`, `window`, `self`) may only be used as the object of
  a member access (`window.location`). Aliasing it (`const g = globalThis; g.Math...`),
  destructuring it or passing it (`Reflect.get(window, 'Math')`) is rejected
  (`client-arithmetic/no-global-object-alias`, scope-based, so a local variable named `self` is
  fine);
- `eval`, implied eval (`setTimeout('...')`) and `new Function` (`no-eval`, `no-implied-eval`,
  `no-new-func`);
- banned properties: `Intl.NumberFormat`, `toFixed`, `toPrecision`, `toLocaleString`,
  `formatNumber` (react-intl), `valueAsNumber`, and `JSON.parse` outside `src/api/` (tests may
  parse JSON files);
- banned imports: react-intl `FormattedNumber`, `FormattedNumberParts`, `FormattedPlural`;
  decimal, money and math libraries (`decimal.js`, `decimal.js-light`, `big.js`, `bignumber.js`,
  `mathjs`, `dinero.js`, `currency.js`, `numeral`, `accounting`, `fraction.js`) and lodash math
  functions (`round`, `sum`, `sumBy`, `add`, `max`, `toNumber`, ...) by name or by path;
- banned operators: binary `- * / % **`, compound `+= -= *= /= %= **=`, unary `+`, unary `-` on
  non-literals, all bitwise operators (`~~x`, `x | 0`, `x >> 0`, core `no-bitwise`), and `++`/`--`
  (`no-plusplus`; only a `for` loop's update clause is allowed);
- an API value field (`amount`, `value`, `low`, `point`, `high`, `step`, `total`, ...) as an
  operand of `+` or of `< > <= >=` (review Q-90, Q-100; local rule
  `client-arithmetic/api-value-operators` in `eslint/client-arithmetic-plugin.js`). Every access
  form counts: `a.amount`, `a['amount']`, ``a[`amount`]``, `a?.amount`, and a variable with
  that name (`const { amount } = a`). The rule looks through wrappers that do not change the
  value: `as`, `satisfies`, `!`, `<T>x`, parentheses, `??`, `||`, `&&`, `c ? x : y` and
  `(a, x)`, so `(a.value ?? '') > (b.value ?? '')` and `(a.amount as string) + 'x'` are
  rejected.
  Decimal strings compare lexicographically (`'10.00' < '9.00'`): **the position of an advertised
  price and the order of rows come only from backend fields** (`comparison.position`, array
  order).

Binary `+` on other operands (string concatenation) and `for (...; i++)` counters are allowed. The rules are
deliberately blunt: without type information a rule cannot know whether an operand came from the
API. A genuine non-business need requires
`// eslint-disable-next-line <rule> -- <reason>`, which is checked in review (unused disables are
errors).

**Allow-listed exceptions:** `src/format/` and `src/api/generated/`. Changes under `src/format/`
(including new sub-folders) need Agent 2 review.
`eslint/no-client-arithmetic.test.ts` lints sample snippets with the whole rule set and proves
each banned construct is rejected (including every Q-100 bypass), ordinary UI code passes,
JSON.parse is allowed only in `src/api/` and tests, JavaScript files are covered, and
`src/format/` is exempt. `eslint/client-arithmetic-plugin.test.ts` runs ESLint's `RuleTester` on
the two local rules with rejecting and accepting cases.

### Review checklist: residual bypasses (review Q-88)

The rule is a type-unaware blocklist and does not catch everything. Reviewers of any change in
`src/` check for:

- [ ] Summation or comparison through **renamed** values (`const a = r.amount; a + b`), operands
      named outside the field list (`(x as string) + (y as string)` where `x` holds an amount), call
      results (`get(r) + get(s)`) or callbacks: especially `items.reduce((s, i) => s + i.x, 0)`
      to "total the expenses". Totals come from the backend (`additional_expenses_total`,
      `trip_expenses`).
- [ ] Numeric conversion by deliberate evasion (`(5).constructor(...)`, `document.defaultView`,
      `localeCompare(..., { numeric: true })`, `padStart` alignment tricks, `Array.prototype.sort`
      without a comparator on numeric strings).
- [ ] Date arithmetic (`d.setDate(d.getDate() + 30)`), e.g. a date-picker limit duplicating the
      backend's L12 rule in local time instead of UTC.
- [ ] New dependencies that calculate (any decimal/money/math/statistics library not in the list).
- [ ] ICU messages with `number`/`date`/`time` arguments or plurals on amounts (also enforced by a
      test, see Internationalization).
- [ ] Any `eslint-disable` of these rules: the stated reason must be a non-business need.

A type-aware rule would close most of these; it is listed under Known M3 items.

### Exact formatting (`src/format/`)

`formatDecimal(value, locale)` and `formatMoney({ amount, currency }, locale)`:

- set `minimumFractionDigits = maximumFractionDigits = ` the string's own decimal count, so Intl
  never rounds and trailing zeros are kept (`"40.10"`, `"630"`, `"1.781"`, `"1.800000"`);
- pass the **string** to `Intl.NumberFormat` (ES2023 Intl.NumberFormat v3 formats decimal strings
  exactly, without a float conversion);
- **verify** the result: localized digits are mapped back to ASCII and must equal the input. If
  not - e.g. an older engine that converts `"123456789012.345678"` to a float - the backend string
  is shown unlocalized (`"123456789012.345678"`, or `"<amount> <currency>"` for money);
- never output negative zero (`"-0.00"` -> `"0.00"`);
- return non-contract strings unchanged (never parsed).

Unit-tested with 0/2/3/6 decimals, de/fr/ar-EG locales, negative values, every money and range
value in fixture E20 (up to `"410000000000.00"` and `"-57571428571.43"`), and a simulated float
engine for the fallback.

## Internationalization

- ICU messages in `src/i18n/messages/<locale>.json` (`en` is the source catalogue); register new
  locales in `src/i18n/locales.ts`. Missing ids fall back to `en`.
- The locale is resolved from `navigator.languages`; `<html lang dir>` is set at startup.
  Direction comes from the locale's likely script (`Intl.Locale#maximize`), so RTL locales need no
  extra configuration.
- CSS uses logical properties only (`margin-inline`, `padding-block`, `border-inline-start`, ...).
- **Business numbers are never formatted by ICU (review Q-89).** Messages receive amounts,
  quantities, percentages and dates as **strings already formatted by `src/format/`**, e.g.
  `"... range of {range}."`. `src/i18n/catalogues.test.ts` parses every
  `src/i18n/messages/*.json` and fails on any `{x, number}` (all styles and skeletons),
  `{x, date}` or `{x, time}` argument, and on `plural`/`selectordinal` unless the argument is an
  allow-listed integer count (`count`, `item_count`, `passenger_count`; `#` inside a plural is
  number-formatted, so additions need review). ICU number formatting rounds: `{v, number}` turns
  `"0.951030"` into `0.951`.

## Security and privacy (ADR-0005, ADR-0007)

- No analytics, tracking, third-party scripts or CDNs. The fonts (IBM Plex Sans, IBM Plex Sans
  Arabic) are bundled and served from our own origin. The one
  third-party request from the browser is for map style and tiles (OpenFreeMap); place search and
  routing go through our backend, in POST bodies. The interface says so (ADR-0010 §5).
- `index.html` has no inline scripts or styles; the built `dist/index.html` references only
  same-origin `/assets/*`. It is compatible with the ADR-0007 CSP, which the server sends as a
  header. (A `<meta>` CSP is not used: Vite's dev server injects an inline HMR preamble.)
- Nothing is written to `localStorage` or `sessionStorage`, including places (tested).
- No secrets in frontend env files: every `VITE_*` value is public. See `.env.example`.

## Dependencies

Runtime:

| Package                                                         | Purpose                                                      | Licence      |
| --------------------------------------------------------------- | ------------------------------------------------------------ | ------------ |
| `react`, `react-dom`                                            | UI library (ADR-0002)                                        | MIT          |
| `react-intl`                                                    | FormatJS ICU messages (ADR-0002)                             | BSD-3-Clause |
| `maplibre-gl`                                                   | Route map, lazy-loaded                                       | BSD-3-Clause |
| `@fontsource/ibm-plex-sans`, `@fontsource/ibm-plex-sans-arabic` | Font files, self-hosted (licence text in `public/licenses/`) | OFL-1.1      |

Development:

| Package                                                                              | Purpose                                                                                                                                                            | Licence    |
| ------------------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------ | ---------- |
| `typescript` (~5.9)                                                                  | Type checking. Pinned to 5.x: TypeScript 7 is not yet supported by `typescript-eslint` (peer `<6.1`) or `openapi-typescript` (peer `^5`)                           | Apache-2.0 |
| `vite`, `@vitejs/plugin-react`                                                       | Dev server, proxy, build                                                                                                                                           | MIT        |
| `openapi-typescript`                                                                 | Generates contract types (ADR-0002)                                                                                                                                | MIT        |
| `vitest`, `jsdom`                                                                    | Unit/component tests in a DOM environment                                                                                                                          | MIT        |
| `@testing-library/react`, `@testing-library/dom` (peer), `@testing-library/jest-dom` | Component tests and DOM matchers                                                                                                                                   | MIT        |
| `eslint`, `@eslint/js`, `typescript-eslint`                                          | Linting, type-aware rules                                                                                                                                          | MIT        |
| `eslint-plugin-react-hooks`                                                          | Hooks correctness rules                                                                                                                                            | MIT        |
| `eslint-config-prettier`                                                             | Disables stylistic rules that conflict with Prettier                                                                                                               | MIT        |
| `globals`                                                                            | Browser/Node global definitions for ESLint                                                                                                                         | MIT        |
| `prettier`                                                                           | Formatting                                                                                                                                                         | MIT        |
| `@formatjs/icu-messageformat-parser`                                                 | Parses ICU catalogues in the Q-89 test. Already installed as a react-intl dependency (same version, deduplicated); declared explicitly because the test imports it | MIT        |
| `@types/node`, `@types/react`, `@types/react-dom`                                    | Type definitions (Node types only for tooling and tests)                                                                                                           | MIT        |

## Known M3 items

- **Q-88 (1) - type-aware arithmetic rule.** The current rules are type-unaware and rely on field
  names (see the review checklist). In M3, add a typed rule (typed linting is already configured)
  that forbids `+` and `< > <= >=` when either operand's type is `number` or `bigint` outside
  `src/format/`, with reasoned disables for layout code. This would also cover renamed values
  and `reduce` callbacks.

- **Q-94 - number-formatting locale.** `resolveLocale` returns only catalogue locales (`en`, `fr`,
  `ar`), so a German browser would see `€1,234.50`. In M3, format numbers, money and dates with
  the user's `navigator.languages` locale (validated with `Intl.NumberFormat.supportedLocalesOf`)
  and use the catalogue locale for text only (CLAUDE.md §4).
- **Q-95 - bidi isolation of money.** Done for the evaluation UI: formatted values are rendered
  inside `<bdi class="value">` (`presentation/useFormat.tsx`).

## Known limitations

- The map, combobox and layout have been checked in desktop Chrome only (390 and 1440 px, light and
  dark, Arabic at 1440 px); not on real phones, in other browsers or with screen readers.
- Vehicle descriptions ("automatic, petrol hybrid") come from the lookup in English and are not
  translated.
- The PWA has no service worker: nothing works offline.
- MapLibre adds about 300 kB gzipped plus a 524 kB worker, downloaded only once a route exists.
- Vehicle market names come from the market id as a region code.

- **Decimal separator.** Inputs must use a dot (`6.5`); a localized comma (`6,5`) is sent as typed
  and rejected by the server with `invalid_decimal` (the hint and the error message say so).
  Localized-decimal normalization is out of scope.
- **Currency picker** is a native `<select>` (type-ahead by code works); there is no free-text
  search.
- **Mock mode and omitted expenses.** The form omits an empty `additional_expenses`, while most
  fixtures send `[]`; the mock matches requests exactly, so in `npm run dev:mock` only fixtures
  without that member (e.g. E26) or with expenses match. Use the real backend for manual testing.
- **Field-error `params`** have no fixed keys in the contract; `min`/`max` are shown when present,
  otherwise a generic message per code (the field hints show the reference bounds).
- **Dates** (`observed_on`, `evaluated_at`) are shown in UTC via `src/format/date.ts`.
- The French and Arabic texts have not been reviewed by a native speaker. Numbers use the
  catalogue locale (Q-94).
- PWA icons are interim SVG marks (files keep their `placeholder-` names). Some platforms need PNG
  icons (192/512) for installation. No service worker.
- 200 responses are checked for their main parts only, not against the whole contract.
- The mock API covers only fixture requests; it is not a backend substitute.
