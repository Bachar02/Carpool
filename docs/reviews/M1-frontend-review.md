# M1 Frontend Review (Agent 2 scaffold)

**Reviewer:** Agent 5, second instance. **Date:** 2026-12-04. **Mode:** read-only. No file under `frontend/` was changed. Probes ran from a scratch area outside the repository.
**Scope:** `frontend/`: the no-client-arithmetic guarantee, the exact format helpers, privacy and security (ADR-0005, ADR-0007), the API client and contract drift protection.
Findings continue the sequence from [M1-evidence-assessment.md](M1-evidence-assessment.md) (Q-80–Q-87).

## 1. Commands run (from `frontend/`, Node v22.18.0)

| Command | Result |
|---|---|
| `npm run typecheck` | exit 0 |
| `npm run lint` | exit 0 (zero warnings) |
| `npm test` | exit 0. 7 files, **125 tests passed** |
| `npm audit --omit=dev` | exit 0, **found 0 vulnerabilities** |
| `npm run gen:api -- --check` | exit 0, "schema.ts is up to date" |

Additional probes, all in scratch:

- **ESLint bypass probe.** 37 snippets linted programmatically with the project's own `no-client-arithmetic` rule set, the same way `eslint/no-client-arithmetic.test.ts` does.
- **Format-helper fuzz.** `src/format/decimal.ts` copied to scratch and run with `node --experimental-strip-types`: 59 locale tags × 24 values (contract and non-contract) × 12 currencies, **13,680 checks**.
- **ICU rounding check.** `intl-messageformat` from `node_modules`.
- **Build-mode probes.** `vite build` in modes production, mock and staging with `VITE_API_MODE=mock`, output to scratch via `--outDir`.

## 2. The no-arithmetic guarantee

The rule set is a type-unaware AST blocklist. It bans:

- `- * / % **` and compound assignment;
- unary `+`, and unary `-` on non-literals;
- numeric globals (`parseFloat`, `parseInt`, `Number`, `Math`, `BigInt`, `isNaN`, `isFinite`);
- `toFixed`, `toPrecision`, `toLocaleString`, `formatNumber`, `valueAsNumber` and `Intl.NumberFormat`;
- `FormattedNumber*` imports;
- `+` when a direct operand is a member access named like an API value field.

The README states the intent honestly: blunt, review-backed. Probe results:

| Construct | Caught? | Matters for M3? |
|---|---|---|
| `a.amount * 2`, `x - y`, `d2.getTime() - d1.getTime()`, `10n ** 2n` | caught | — |
| `Intl.NumberFormat` via destructuring or `Intl['NumberFormat']` | caught | — |
| `import * as RI from 'react-intl'; RI.FormattedNumber` | caught | — |
| `const { formatNumber } = intl` | caught | — |
| `+` on **destructured** fields (`const { amount } = a; amount + b`) | **bypass** | **Yes**: idiomatic React props destructuring |
| `+` on computed (`a['amount']`), optional-chained (`a?.amount`) or call results (`get(a) + get(b)`) | **bypass** | Yes |
| `items.reduce((s, i) => s + i.n, 0)` | **bypass** | **Yes**: the obvious way to "total the expenses" in an expense list |
| Numeric conversion via `JSON.parse(a.amount)`, `globalThis.Number(...)`, `window.Math.round(...)`, `(5).constructor(...)` | **bypass** | Medium: `JSON.parse` is a plausible accident; the others are deliberate evasion |
| Bitwise `~~x`, `x \| 0`, `x >> 0` | **bypass** | Low: integer truncation only |
| Third-party math (`import { round } from 'lodash'`, decimal.js, big.js, dinero, currency.js) | **bypass** (no import restriction) | **Yes**: a developer "doing it properly" with a decimal library is the most plausible violation |
| ICU message arguments `{v, number}` / `{v, number, ::currency/EUR}` | **not lintable** (lives in JSON catalogues) | **Yes**, see Q-89 |
| `i++`, `--i` | bypass | No: loop counters |
| Template literal `` `${a.amount}${b.amount}` `` | bypass | No: string concatenation, no digits change |
| `padStart`, `localeCompare(..., { numeric: true })` | bypass | Low |
| Relational comparison of decimal strings (`a.amount > b.amount`) | bypass | **Yes**: silently wrong (lexicographic), see Q-90 |
| `d.setDate(d.getDate() + 30)` | bypass | Low: a date-picker limit would duplicate L12 in local time rather than UTC |
| BigInt literal `10n` | bypass | No: no operator possible without being caught |
| `Intl.PluralRules` | not restricted | No: plural selection on integer counts is legitimate |
| `.js` files in `src/` | **not covered** (`files: src/**/*.{ts,tsx}`) | Low (Q-93) |
| Anything under `src/format/**`, including new sub-folders | exempt by design | Low: needs ownership in review |

**Assessment:** the rules reliably stop the *direct* constructs (multiply, divide, subtract, parse) that are needed to reimplement the calculation. The realistic M3 failure paths are summation through destructured or reduced values with a conversion that is not banned, a decimal or utility library, ICU number arguments and string comparisons. Typed linting is already enabled (`strictTypeChecked`, `projectService`), so a type-aware check is affordable.

## 3. Format helpers (`src/format/decimal.ts`)

Design:

- The fraction-digit count is fixed to the input's own decimals (min = max).
- The value is passed to Intl as a string.
- The localized digits are mapped back to ASCII and must equal the input exactly, otherwise the backend string is returned unlocalized.
- Negative zero is stripped before formatting.
- Non-contract strings pass through untouched.

Fuzz results (13,680 checks):

- **0 digit changes** and **0 negative-zero outputs**, in decimal and currency style, across Latin, Arabic-Indic (`ar-EG`), Persian (`fa`), Devanagari, Thai, Tamil, Han (`zh-u-nu-hanidec`, e.g. `四〇.九五`), Indian grouping (`en-IN`, `1,23,45,67,89,012.345678`), Swiss apostrophe grouping, and RTL locales with bidi marks.
- 12-integer + 6-decimal maximum values are formatted exactly on Node 22, or fall back.
- Currencies with 0 or 3 minor units (JPY, KWD, BHD) keep **all** supplied digits. For example JPY `630.5` gives `￥630.5`, so a canonical unit price is never rounded to minor units.
- Non-contract inputs (`1e5`, `' 1.0'`, `01.5`, `1.`, `abc`) are returned exactly as given.
- An invalid locale or unknown currency falls back to `"<amount> <currency>"`.

The self-verification makes the "never changes digits" guarantee hold on any engine: an engine that converts to float fails the round-trip and falls back. **No defect found in the digit guarantee.** Two presentation notes are recorded as Q-94 and Q-95.

## 4. Privacy and security (ADR-0005, ADR-0007)

| Check | Result |
|---|---|
| Client storage (`localStorage`, `sessionStorage`, IndexedDB, cookies, Cache API, service worker) | none in `src/`, `public/` or `index.html` |
| Third-party requests (URLs, CDNs, fonts, analytics, beacons, WebSocket, EventSource) | none. The only absolute URLs are the SVG `xmlns` namespaces in the icons, which make no request. `styles.css` uses system fonts. |
| Same-origin client | `API_BASE_PATH = '/api'` (relative), `credentials: 'same-origin'`, `cache: 'no-store'`. Dev proxy to 127.0.0.1 only, `strictPort`, `fs.strict` with a narrow allow-list. |
| Timeout | 15 s `AbortController` covering headers **and** body read. An abort during `response.json()` is classified as `timeout`. Tested. |
| `index.html` CSP compatibility | Source and **built** `index.html` have no inline script, style or handler. The built bundle contains no `eval(` or `new Function`. `<meta name="referrer" content="no-referrer">` is present. The ADR-0007 header itself cannot be verified yet (nothing serves `dist/` with headers in M1). |
| Source maps | `build.sourcemap: false` |
| Mock in production | blocked only for `--mode production`, see **Q-91** |
| 200 bodies | trusted, not re-validated at runtime (documented choice, backed by backend contract tests). Accepted for M1. |

## 5. API client and contract drift

- **Outcome mapping.** The discriminated union covers `ok`, `validation_failed` (422 + `validation_failed` + `errors[]`), `problem` (any problem+json, any status), `network_error` (`timeout` / `network`), `unexpected_response` (non-JSON, malformed JSON, non-problem body) and `mock_error` (mock only). Each branch has a unit test. The 422-without-`errors` case degrades to `problem`, which is correct.
- **Strict closed-set problem parsing** turns an *additive* backend change into a total loss of field errors (Q-92).
- **Drift protection.** `gen:api -- --check` regenerates from `contracts/openapi.yaml` and compares after normalising line endings: up to date today. `problem.ts` uses `Record<Code, true>` so a changed enum fails typecheck, which is good. However:
  - the check runs only when invoked manually;
  - no CI exists (`.github/` absent; ADR-0008 defers the CI choice to M5);
  - `npm test` and `npm run lint` do not include it;
  - risk R-05 says "generated TS types checked in CI", and the M1 plan says "with a CI check for drift" (Q-93).

## 6. Findings

### Q-88 — Medium — The arithmetic rule is bypassed by destructuring, reduce, `JSON.parse`, `globalThis.*` and third-party math libraries

- **Evidence:** §2 probe. 28 of 37 probe snippets pass lint. Several of those pass legitimately (`-1`, template literals, `Intl.PluralRules`); a few more are deliberate evasions (`Reflect.get(Intl, 'NumberFormat')`, `(5).constructor`). These are the realistic M3 paths:
  - `const { amount } = a; amount + b`;
  - `items.reduce((s, i) => s + i.n, 0)`;
  - `JSON.parse(x.amount)`;
  - `import { round } from 'lodash'`, decimal.js and similar.
- **Recommendation (M3 entry, Agent 2):**
  1. Add a **type-aware** check: forbid `+` and relational operators where either operand's type is `number` or `bigint` outside `src/format/`. Layout code can use a disable comment with a reason. Typed linting is already configured.
  2. Restrict `globalThis.*` / `window.*` access to `Number`, `Math`, `parseFloat` and `parseInt` (`no-restricted-properties` with `object: 'globalThis'` / `'window'`).
  3. Restrict `JSON.parse` outside `src/api/`.
  4. Add `no-restricted-imports` patterns for decimal and math libraries (`decimal.js`, `big.js`, `bignumber.js`, `dinero.js`, `currency.js`, `numeral`, `mathjs`, `lodash/*` math functions).
  5. Enable core `no-bitwise`.
  6. Add these snippets to `no-client-arithmetic.test.ts`.

### Q-89 — Medium — ICU number arguments in message catalogues round backend values, invisibly to lint

- **Evidence:** with `intl-messageformat` from `node_modules`, `{v, number}` with `'0.951030'` gives `0.951`; `{v, number, ::currency/EUR}` with `'1.775'` gives `€1.78`; `{v, number, integer}` with `'6.5'` gives `7`. The current `en.json` has no such argument. M3 copy for codes with params (`typical_min`, `lower_pct`, `age_days`, …) is where this would appear.
- **Recommendation:** add a catalogue test that parses every `src/i18n/messages/*.json` message and rejects `number` / `date` / `time` arguments (`plural` and `select` stay allowed). Values are passed pre-formatted from `src/format/` as strings. Document this in the README rule section.

### Q-90 — Low — Relational comparison of decimal strings is unguarded and silently lexicographic

- **Evidence:** `a.amount > b.amount` passes lint. `'10.00' > '9.00'` is `false`. A client-side "is advertised above high" check, highlight or sort (for example of the occupancy rows) would be wrong without any error.
- **Recommendation:** cover this in Q-88 (1). The README should state that position and ordering come only from backend fields (`position`, row order).

### Q-91 — Medium (latent) — The mock-in-production guard only blocks `--mode production`

- **Evidence:** `vite.config.ts` throws only when `apiMode === 'mock' && command === 'build' && mode === 'production'`. With `VITE_API_MODE=mock`:
  - `vite build --mode production` exits 1, as intended;
  - **`--mode mock` and `--mode staging` exit 0**.
  Today the three bundles are byte-identical (`index-BFRqSwCV.js`), because `App` does not import `createEvaluationApi` yet. Once M3 wires it, a staging or demo build would ship synthetic fixtures as results.
- **Recommendation (before M3 wiring):** reject `mock` for **every** `build` command unless an explicit, documented opt-in such as `ALLOW_MOCK_BUILD=1` is set for test-only artefacts. Add a test or script that scans `dist/` for fixture markers (`evaluated_at`, fixture ids, "MOCK") after `npm run build`.

### Q-92 — Low — An additive problem or field-error code drops all field-level errors

- **Evidence:** `isProblem` requires every `errors[].code` to be in the generated enum. A backend that adds a field-error code (an additive, minor contract change) makes the whole 422 an `unexpected_response`, and the UI loses every per-field message, including the known ones. This behaviour is tested and intentional ("unknown code → unexpected_response"), but it is not forward-compatible.
- **Recommendation:** keep the typecheck-time exhaustiveness, but at runtime accept unknown codes and map them to a generic per-field message, so known errors are still shown. Agent 1 to confirm the contract-evolution policy for error codes.

### Q-93 — Low — Contract drift check and lint coverage gaps

- **Evidence:**
  - `gen:api -- --check` passes, but nothing runs it automatically. There is no CI; `npm test` and `lint` do not call it; R-05 and the M1 plan say "CI".
  - The arithmetic rules apply to `src/**/*.{ts,tsx}` only: a `.js`, `.jsx` or `.mjs` file under `src/` is unchecked, and Vite would bundle it.
- **Recommendation:**
  - Add the drift check to `npm test` (or a `verify` script used by the release checklist) until CI is chosen. Agent 1 to correct the R-05 wording to the actual mechanism.
  - Widen the rule glob to `src/**/*.{ts,tsx,js,jsx,mjs}`, or forbid JS files in `src/`.

### Q-94 — Low — Number formatting locale is coupled to the message-catalogue locale

- **Evidence:** `resolveLocale` returns only catalogue locales (`en` today), and that locale is what formatting will receive. A German-locale browser therefore gets `€1,234.50` instead of `1.234,50 €` until a German catalogue exists. CLAUDE.md §4 separates locale formatting from language.
- **Recommendation (M3):** format numbers, money and dates with the user's resolved `navigator.languages` locale (validated with `Intl.NumberFormat.supportedLocalesOf`). Use the catalogue locale for text only.

### Q-95 — Info — Fallback string is not bidi-isolated

- **Evidence:** the `"<amount> <currency>"` fallback (for an unknown currency, an invalid locale or an inexact engine) has no bidi isolation. In RTL pages a negative amount can render visually reordered.
- **Recommendation:** wrap rendered values in `<bdi>` or `dir="ltr"` spans in M3 components. Negligible today.

### Q-96 — Info — Verified positives

- **Evidence:**
  - Exact formatting holds on 13,680 fuzz checks.
  - No storage and no third-party requests.
  - Source and built HTML are CSP-compatible.
  - The timeout covers the body read.
  - Source maps are off.
  - `npm audit --omit=dev`: 0 vulnerabilities.
  - Typecheck, lint and 125 tests pass.
- **Recommendation:** none. Re-verify the CSP header end to end once a server serves `dist/` (M3/M5).
