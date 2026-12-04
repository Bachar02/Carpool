# Frontend (web client)

**Owner:** Agent 2. **Status: M1 scaffold only.** There is no evaluation UI yet (that is M3). This
package contains the app shell, the generated API types, the API client boundary, a fixture-backed
mock API, and the lint rules that keep business arithmetic out of the client.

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

## Scripts and quality gates

| Command                           | Purpose                                                                                                                                        |
| --------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------- |
| `npm run typecheck`               | `tsc -b` over app, test and tooling configs                                                                                                    |
| `npm run lint`                    | ESLint (type-checked, zero warnings allowed), includes the no-client-arithmetic rules                                                          |
| `npm test`                        | Vitest, single run (`npm run test:watch` for watch mode)                                                                                       |
| `npm run gen:api`                 | Regenerates `src/api/generated/schema.ts` from `../contracts/openapi.yaml`                                                                     |
| `npm run gen:api -- --check`      | **Drift check**: exits 1 if the committed file differs from a fresh generation; writes nothing. `npm run gen:api:check` is an identical alias. |
| `npm run build`                   | Typecheck, then production build to `dist/`                                                                                                    |
| `npm run format` / `format:check` | Prettier                                                                                                                                       |
| `npm audit --omit=dev`            | Runtime dependency advisories                                                                                                                  |

The quality gates from `docs/engineering/testing-and-integration.md` §3 are: `typecheck`, `lint`,
`test`, `gen:api -- --check`, `audit --omit=dev`.

## Layout

```
src/
  api/
    generated/schema.ts         GENERATED from contracts/openapi.yaml - never edit by hand
    types.ts                    Contract type aliases, EvaluationApi interface, outcome unions
    client.ts                   fetch implementation (same-origin /api, timeout, problem+json)
    problem.ts                  Runtime guards for problem+json bodies
    mock/mockEvaluationApi.ts   MOCK implementation replaying contract fixtures
    index.ts                    createEvaluationApi(): picks http or mock from VITE_API_MODE
  format/                       The ONLY place that formats numbers (exact Intl formatting)
  i18n/                         Locale resolution, text direction, ICU message catalogues
  App.tsx, main.tsx, styles.css App shell
eslint/no-client-arithmetic.js  Plan §7 lint rules (+ test proving they reject violations)
scripts/gen-api.mjs             Type generation and drift check
public/manifest.webmanifest     PWA manifest; icons/placeholder-*.svg are PLACEHOLDERS
```

## API boundary

`EvaluationApi` (`src/api/types.ts`) has two methods, `evaluate(request)` and `getReference()`.
Both resolve to a discriminated union and never throw:

| `kind`                | Meaning                                                                                   |
| --------------------- | ----------------------------------------------------------------------------------------- |
| `ok`                  | 200 with the contract body (`result` / `data`); `origin` is `http` or `mock`              |
| `validation_failed`   | 422 problem+json with `code: validation_failed` and `errors` (evaluate only)              |
| `problem`             | Any other problem+json (400, 413, 415, 429, 500, ...)                                     |
| `network_error`       | `reason: timeout` (default 15 s, AbortController) or `network` (fetch rejected)           |
| `unexpected_response` | Not JSON/problem+json, malformed JSON, or an unknown problem code (e.g. a proxy 502 page) |
| `mock_error`          | Mock only: no fixture matches the request (always prefixed `MOCK:`)                       |

The HTTP client calls only the relative, same-origin paths `/api/v1/evaluations` and
`/api/v1/reference` (ADR-0007): no absolute URLs and no CORS anywhere. In development the Vite
proxy forwards `/api/*` to `http://127.0.0.1:8000` **and strips the `/api` prefix**, because the
backend serves `/v1/...` and `/health` at its root. 200 bodies are not re-validated at runtime;
the backend is checked against the contract by Agent 5's conformance tests.

### Selecting the implementation (`VITE_API_MODE`)

- `http` (default) - the real backend.
- `mock` - `npm run dev:mock` (or `VITE_API_MODE=mock` in `.env.local`). Validated in
  `vite.config.ts`; any other value fails at startup. **A production build with `mock` fails**, and
  in `http` mode the mock module and its fixtures are eliminated from the bundle.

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

## Rule: no client-side business arithmetic (plan §7, calculation-spec §9)

The backend is authoritative for every amount, rounding and unit conversion. The client only
formats backend strings. `eslint/no-client-arithmetic.js` enforces this in `src/` (tests included):

- banned globals: `parseFloat`, `parseInt`, `Number`, `Math`, `BigInt`, `isNaN`, `isFinite`;
- banned properties: `Intl.NumberFormat`, `toFixed`, `toPrecision`, `toLocaleString`,
  `formatNumber` (react-intl), `valueAsNumber`;
- banned imports: react-intl `FormattedNumber`, `FormattedNumberParts`, `FormattedPlural`;
- banned syntax: binary `- * / % **`, compound `+= -= *= /= %= **=`, unary `+`, unary `-` on
  non-literals, and `+` with an API value field operand (`x.amount + ...`).

Binary `+` on other operands (string concatenation) and `++` counters are allowed. The rules are
deliberately blunt: without type information a rule cannot know whether an operand came from the
API. A genuine non-business need requires
`// eslint-disable-next-line <rule> -- <reason>`, which is checked in review (unused disables are
errors).

**Allow-listed exceptions:** `src/format/` and `src/api/generated/`.
`eslint/no-client-arithmetic.test.ts` lints sample snippets programmatically and proves each
banned construct is rejected, ordinary UI code passes, and `src/format/` is exempt.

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

## Security and privacy (ADR-0005, ADR-0007)

- No analytics, tracking, third-party scripts, fonts or CDNs. System fonts only.
- `index.html` has no inline scripts or styles; the built `dist/index.html` references only
  same-origin `/assets/*`. It is compatible with the ADR-0007 CSP, which the server sends as a
  header. (A `<meta>` CSP is not used: Vite's dev server injects an inline HMR preamble.)
- Nothing is written to `localStorage` or `sessionStorage` in M1 (tested).
- No secrets in frontend env files: every `VITE_*` value is public. See `.env.example`.

## Dependencies

Runtime:

| Package              | Purpose                          | Licence      |
| -------------------- | -------------------------------- | ------------ |
| `react`, `react-dom` | UI library (ADR-0002)            | MIT          |
| `react-intl`         | FormatJS ICU messages (ADR-0002) | BSD-3-Clause |

Development:

| Package                                                                              | Purpose                                                                                                                                  | Licence    |
| ------------------------------------------------------------------------------------ | ---------------------------------------------------------------------------------------------------------------------------------------- | ---------- |
| `typescript` (~5.9)                                                                  | Type checking. Pinned to 5.x: TypeScript 7 is not yet supported by `typescript-eslint` (peer `<6.1`) or `openapi-typescript` (peer `^5`) | Apache-2.0 |
| `vite`, `@vitejs/plugin-react`                                                       | Dev server, proxy, build                                                                                                                 | MIT        |
| `openapi-typescript`                                                                 | Generates contract types (ADR-0002)                                                                                                      | MIT        |
| `vitest`, `jsdom`                                                                    | Unit/component tests in a DOM environment                                                                                                | MIT        |
| `@testing-library/react`, `@testing-library/dom` (peer), `@testing-library/jest-dom` | Component tests and DOM matchers                                                                                                         | MIT        |
| `eslint`, `@eslint/js`, `typescript-eslint`                                          | Linting, type-aware rules                                                                                                                | MIT        |
| `eslint-plugin-react-hooks`                                                          | Hooks correctness rules                                                                                                                  | MIT        |
| `eslint-config-prettier`                                                             | Disables stylistic rules that conflict with Prettier                                                                                     | MIT        |
| `globals`                                                                            | Browser/Node global definitions for ESLint                                                                                               | MIT        |
| `prettier`                                                                           | Formatting                                                                                                                               | MIT        |
| `@types/node`, `@types/react`, `@types/react-dom`                                    | Type definitions (Node types only for tooling and tests)                                                                                 | MIT        |

## Known limitations (M1)

- No evaluation UI, forms, or result presentation (M3). The app shell does not call the API yet.
- PWA icons are SVG placeholders. Some platforms need PNG icons (192/512) for installation; final
  artwork is pending. No service worker (offline support is not in M1 scope).
- 200 responses are trusted to match the contract (no runtime schema validation in the client).
- The mock API covers only fixture requests; it is not a backend substitute.
- Only the `en` catalogue exists; RTL behaviour is implemented via logical CSS and `dir`, but not
  yet visually verified with a real RTL catalogue (M4).
