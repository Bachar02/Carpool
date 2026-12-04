# M1 Execution Plan — Core Domain and Calculator

**Status:** APPROVED (product owner, 2026-12-03). Entry criteria met at M0 closure (§2). Backend calculation engine first; frontend integration follows the contract; no provider implementations.
**Owner:** Agent 1. **Milestone lead:** Agent 3 (AGENT_TEAM §12).

## 1. Goal and scope

Deliver the authoritative, exactly computed evaluation engine behind `POST /v1/evaluations` and `GET /v1/reference`, so that it reproduces all contract fixtures with exact JSON equality.

**In scope:** backend scaffold, domain engine, API layer, validation, reference data, the security and logging baseline needed for local use, a frontend contract-type scaffold, and the M1 fixture additions.
**Out of scope:** provider adapters and lookup endpoints (M2), the evaluation UI (M3), any database, deployment (M5).

## 2. Entry criteria

All three were met on 2026-12-03:

1. The product owner approved the limits L1–L15 (with D10 zero-distance rejection and D11 low official ratings), occupancy option C (D12), and this plan.
2. Agent 1 updated the contract, spec and fixtures for option C (`occupant_count` 2–8 including the driver), and Agent 5 re-verified them (review round 4).
3. Agent 1 added the deferred fixtures (E23–E31, X17–X23, R01), and Agent 5 verified them:
   - Q-29 precedence cases and Q-34 gaps;
   - an inward-rounding warning case, e.g. an mpg_us value just above the typical maximum (Q-37);
   - a full `GET /v1/reference` expected-response fixture (Q-37).

## 3. Ownership

| Agent | M1 responsibility | Paths (exclusive write) |
|---|---|---|
| Agent 1 | Contract, fixtures, `ports/` interfaces, integration, the M1 exit report | `contracts/`, `docs/adr/`, `docs/architecture/`, `backend/src/carpool_eval/ports/` |
| **Agent 3** | Scaffold, domain, application, API, config, unit and API tests | `backend/` except `adapters/`, `ports/`, `tests/verification/`, `tests/contract/`, `tests/adapters/`, `data/` |
| Agent 4 | ISO 4217 currency table with provenance (no providers yet) | `backend/data/iso4217.csv`, `docs/data/currency-source.md` |
| Agent 5 | Independent oracle, contract conformance, property tests, review | `backend/tests/verification/`, `backend/tests/contract/`, `docs/reviews/` |
| Agent 2 | Frontend scaffold and generated types only; **no calculation code** | `frontend/` |

## 4. Calculation engine sequence (Agent 3; each step ships with its tests)

Each step is a short branch `m1/<area>` with local commits, Agent 5 review where marked, then a local merge.

1. **Scaffold:** `backend/` with uv (Python 3.13), ruff, mypy --strict, import-linter layer rules, pytest, Hypothesis, pip-audit; `config.py` with startup validation; `.env.example`.
2. **`domain/numbers.py`:** decimal-string → `Fraction` parsing (full match), and output formatters (half away from zero, exact decimal places, no `-0`, no exponent).
3. **`domain/units.py`:** exact constants and every §4 conversion and inverse. Property tests: round-trips, inverse symmetry. *Agent 5 review.*
4. **`domain/money.py` and `currency_table.py`:** `Money` value object with currency-equality enforcement; the injected currency table and its exclusions (§5.5).
5. **`domain/consumption.py` and `estimate.py`:** §6 core calculation, §7 sharing, §8 bands and occupancy scenarios. Invariant property tests. *Agent 5 review.*
6. **`domain/presentation.py`:** §9 detail rounding, step computation, presented ranges, §10 comparison. Boundary property tests (decade edges). *Agent 5 review: highest risk.*
7. **`domain/explanations.py`:** confidence, the ordered assumption, limitation and warning codes, and date rules (§11).
8. **`domain/limits.py` and `domain/validation.py`:** one module holds every limit constant (L1–L14). Pure checks return pointer and code. The API validator imports these constants and never redefines them. L13 (decimal syntax) is also enforced by the strict API models, and L15 (body size) lives only in API middleware.

## 5. Contract-first API (Agent 3)

1. `api/models.py`: Pydantic v2 **strict** models mirroring `contracts/openapi.yaml`, with no coercion and unknown fields forbidden.
2. `api/validation.py`: three-phase validator with the precedence of spec §5.4. The error mapper replaces FastAPI's default 422 with problem+json.
3. `api/routes.py`: `POST /v1/evaluations`, `GET /v1/reference`, `GET /health`, and 404/405 problem responses.
4. Middleware: streaming 16 KiB body limit, server-generated request id, structured logging with the default access log disabled, security headers, no CORS (ADR-0005, ADR-0007).
5. `main.py`: the composition root. It loads the currency table, injects the clock (whole-second UTC) and wires the application.

## 6. Test strategy

| Layer | Owner | Gate |
|---|---|---|
| Domain unit and property (Hypothesis, derandomized in CI) | Agent 3 | 100 % branch coverage of `domain/`, measured with `coverage.py` (dev-only; ADR-0002 is now Accepted, so this is recorded in a new ADR-0008 at M1 start) |
| **All contract fixtures** (54 evaluation fixtures plus R01): full-response equality and 422 error-set equality | Agent 3 | 100 % pass |
| Independent oracle on the fixtures plus generated and boundary inputs; must not import `carpool_eval.domain` | Agent 5 | 0 differences |
| Contract conformance: response validation against `openapi.yaml` with ECMA full-match patterns, plus the non-schema rules (testing doc §2) | Agent 5 | 0 violations |
| Security, privacy and logging tests (headers, no CORS, 413 including chunked bodies, no input values in logs) | Agent 3, verified by Agent 5 | pass |
| Static analysis and supply chain: ruff, mypy --strict, import-linter, pip-audit; `npm audit --omit=dev` (frontend scaffold, Agent 2); repository secret scan | Agent 3 / Agent 2 | clean; no high or critical advisories; no secrets |
| OpenAPI document validation: `openapi-spec-validator` via uvx (dev tool, no runtime dependency) | Agent 5 | OK |

The Agent 5 scratch scripts (`oracle2.py` etc.) move into `backend/tests/verification/` at the start of M1.

## 7. Frontend integration (Agent 2, limited in M1)

- Scaffold `frontend/` (React, TypeScript strict, Vite, PWA manifest, FormatJS, Vitest).
- Generate types from `contracts/openapi.yaml` into `src/api/generated/`, with a CI check for drift.
- Build a fixture-backed mock API that replays `contracts/fixtures/` so M3 UI work can start without a backend.
- **Rule:** no arithmetic on business values in the client. A lint rule and review check forbid importing or recomputing amounts; formatting goes only through `Intl` on backend-provided strings.

## 8. Provider integration boundaries

- No provider code in M1. Agent 1 defines `ports/` interfaces (route distance, vehicle consumption reference, energy price) as **typed stubs with no implementations**, to fix the M2 boundary.
- The evaluation endpoint never calls a port (ADR-0001). Lookups are separate M2 endpoints.
- Agent 4 starts provider *research only* (coverage, licensing, free tiers) in parallel, with no integration.

## 9. Definition of done and release gates (M1 exit)

1. All fixtures pass, and Agent 5's independent oracle agrees on fixtures and generated inputs.
2. All gates in §6 pass, as run and reported by the agent concerned (never assumed).
3. OpenAPI document validated (`openapi-spec-validator` via uvx) and responses conform.
4. No open Critical or High findings in Agent 5's M1 review.
5. README setup instructions verified on a clean checkout. Spec, ADRs and risk register synchronized.
6. Handoffs in the AGENT_TEAM §14 format from every agent. Local commits under the product owner's identity. **No push without product-owner approval.**

## 10. Risks specific to M1

- Pydantic strict-mode edge cases (`2.0`, booleans, `null`) need explicit tests; library behaviour has not yet been verified locally.
- Exact `Fraction` formatting at large magnitudes (E20) must avoid float conversion anywhere.
- Ownership conflicts in `backend/pyproject.toml`: Agent 3 owns it; others request dependency additions.
