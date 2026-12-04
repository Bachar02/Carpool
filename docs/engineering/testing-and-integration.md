# Testing Conventions and Integration Workflow

**Owner:** Agent 5 (accountable). Collaborator: Agent 1 for §4–§5 (integration workflow, contract changes).
Agent roles, the handoff format and the definition of done are defined in [AGENT_TEAM.md](../../AGENT_TEAM.md) §9–§10 and are not repeated here.

## 1. Test layers

| Layer | Location | Owner | Tools | Network |
|---|---|---|---|---|
| Domain unit | `backend/tests/unit/` | Agent 3 | pytest, Hypothesis | Forbidden |
| API | `backend/tests/api/` | Agent 3 | pytest + FastAPI TestClient | Forbidden |
| Independent verification | `backend/tests/verification/` | Agent 5 | pytest, `fractions.Fraction` oracle | Forbidden |
| Contract conformance | `backend/tests/contract/` | Agent 5 | OpenAPI response validation (library chosen in M1, justified) | Forbidden |
| Adapter | `backend/tests/adapters/` | Agent 4 | pytest, recorded or synthetic responses (labeled `MOCK`) | Forbidden in CI |
| Frontend unit/component | `frontend/src/**/*.test.tsx` | Agent 2 | Vitest, Testing Library | Forbidden |
| End-to-end + accessibility | `e2e/` | Agent 5 with Agent 2 | Playwright, axe-core | Local backend only |

CI never calls real external providers. Live-provider smoke checks are manual, opt-in, and documented by Agent 4 in M2.

## 2. Conventions

- **Determinism:** the clock is injected. There is no randomness except in Hypothesis, which uses a fixed seed in CI (`derandomize=True`) and prints failing examples.
- **Fixtures first:** every fixture in `contracts/fixtures/evaluations/` must pass the API tests (full-response equality) *and* the independent oracle.
- **Independent oracle (Agent 5):** written from `calculation-spec.md` alone. It uses `Fraction` exact arithmetic, like the domain itself (calculation-spec §3), but is a separate implementation. It **must not import** `carpool_eval.domain`. Its code is reviewed for independence, not copied from the implementation. The M0 scratch oracle moves to `backend/tests/verification/` in M1.
- **Exact expectations:** outputs are compared as strings (trailing zeros included). No tolerances; floor and ceiling have no safe tolerance.
- **Full-match regex semantics** in every Python harness that applies contract patterns (ECMA-262 `$` = end of input).
- **Rules JSON Schema cannot express** must be asserted by contract tests (review Q-33):
  - presented values use exactly the step's decimal places;
  - `PresentedRange.currency` equals the result currency;
  - array orders (assumptions, steps, factors, scenarios);
  - `evaluated_at` is in `Z` form with whole seconds;
  - `occupant_count` is rejected when sent as `3.0` (strict mode; fixture X12);
  - `contribution_by_occupant_count` has exactly the rows 2…8 in order, and each row's `cost_sharing_divisor` follows calculation-spec §7.
- **Naming:** `test_<unit>_<behaviour>_<condition>`, e.g. `test_contribution_divides_by_occupants_when_driver_included`.
- **Mock data is labeled:** files and constants containing synthetic data include `mock`/`synthetic` in the name and are never used outside tests or local mode.

### Required property tests (Hypothesis)

- Unit round-trips (`mi → km → mi`, mpg ↔ L/100 km) are exact in `Fraction`.
- The domain produces the same output as the oracle on generated inputs, including inputs placed on rounding boundaries (decade edges, exact step multiples).
- Energy cost is linear in distance, consumption and price.
- `contribution × divisor == trip_expenses` (unrounded).
- Contribution is non-increasing in `occupant_count`.
- `presented_low ≤ presented_point ≤ presented_high`, and the presented range contains the unrounded range.
- Outputs never negative. Outputs never use exponent notation.
- Mixed-currency money arithmetic always raises.

### Required failure-path tests

Every 422 code in the contract has at least one fixture (`x*.json`) and an API test asserting the pointer, code and precedence (calculation-spec §5.4). Also required:

- Malformed JSON (400), wrong content type (415), oversize body including chunked (413).
- Strict-mode rejections: `2.0`, `"2"`, `true` as integers; numbers as decimals; `"350\n"`, `" 350"`.
- Unknown fields; error bodies never echo input values.
- Log lines contain no query string, body or IP address (ADR-0005).
- Security headers present and no CORS headers (ADR-0007).

## 3. Quality gates (run before every commit that touches code)

| Area | Commands (introduced in M1/M3) |
|---|---|
| Backend | `uv run ruff check`, `uv run ruff format --check`, `uv run mypy --strict`, `uv run lint-imports`, `uv run pytest`, `uv run pip-audit` |
| Frontend | `npm run typecheck`, `npm run lint`, `npm test`, `npm run gen:api -- --check`, `npm audit --omit=dev` |
| Repository | Secret scan (tool chosen in M1, ADR-0007) |
| E2E | `npx playwright test` (before milestone exit) |

The exact commands are documented in the README once they exist. Never report a gate as passed unless it was run.

## 4. Integration workflow

1. **Task brief** (Agent 1): problem, acceptance criteria, owner, files/modules, contracts touched, required tests (AGENT_TEAM §9 step 1).
2. **Branch:** `m<milestone>/<area>-<short-name>` (e.g. `m1/domain-units`). Local commits under the product owner's identity, without AI attribution (CLAUDE.md §20).
3. **Implement and test** within owned paths. Run the quality gates.
4. **Handoff** in the AGENT_TEAM §14 format.
5. **Independent review** (Agent 5) for risk-sensitive changes: calculations, contract, validation, privacy, security. Findings go to `docs/reviews/`.
6. **Integration** (Agent 1): merge locally into `main` after the gates pass and findings are resolved or accepted.
7. **Push:** only after a summary to the product owner and their explicit approval.

## 5. Contract-change process

1. The requester describes the change and why.
2. Agent 1 edits `contracts/openapi.yaml` and bumps `info.version` (minor = additive, major = breaking → `/v2`).
3. Fixtures and calculation-spec are updated in the same change, and `methodology_version` is bumped if semantics changed.
4. Agent 2 regenerates frontend types. Agent 3 updates the models. Agent 5 updates conformance tests.
5. Changes affecting pricing semantics, privacy or scope need product-owner approval first.
