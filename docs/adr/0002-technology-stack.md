# ADR-0002 — Technology stack

**Status:** Proposed. Direction approved by the product owner on 2026-12-03; this text awaits final M0 approval.

## Context

The stack needs exact decimal arithmetic, strict validation at boundaries, a machine-readable API contract, internationalization (including right-to-left languages) and low operating cost. A future ML capability (CLAUDE.md §23) will very likely be Python-based.

## Decision

| Concern | Choice | Notes |
|---|---|---|
| Backend language | **Python 3.13** | Standard-library `fractions` (exact domain arithmetic, ADR-0003) and `decimal` (output formatting only). The local machine has 3.9; uv installs 3.13 per project. |
| Backend framework | **FastAPI** + **Pydantic v2** (strict mode) | Validation at the boundary; problem+json error mapping is custom (ADR-0004). |
| Supply-chain checks | **pip-audit**, **npm audit**, a secret scanner (chosen in M1) | ADR-0007 |
| Python tooling | **uv** (env, lockfile, Python version), **ruff** (lint + format), **mypy --strict**, **import-linter** (layer rules) | |
| Backend tests | **pytest**, **Hypothesis** (property-based) | |
| HTTP client (M2) | **httpx** | Explicit timeouts, bounded retries with backoff |
| Frontend | **React + TypeScript (strict) + Vite**, PWA (installable, responsive) | No server-side rendering |
| Frontend i18n | **FormatJS (react-intl)** with ICU messages; browser `Intl` for number, currency and unit formatting; CSS logical properties for RTL | |
| API types in frontend | Generated from `contracts/openapi.yaml` (e.g. `openapi-typescript`) | Never hand-written |
| Frontend tests | **Vitest** + Testing Library; **Playwright** + **axe-core** for e2e and accessibility | |
| Lint/format (frontend) | ESLint + Prettier | |
| Local services | Docker Compose only when a service is needed (none in M1) | |
| Database | **None in M0/M1.** If M2 vehicle data needs one, PostgreSQL + Alembic via a new ADR | |
| Hosting | Postponed to M5. Target: one container plus static assets on any host | |

Dependency additions beyond this list need a short justification in the pull/commit description (benefit, maintenance, licence).

## Consequences

- Two languages. The OpenAPI contract plus generated types bridge them, and the boundary structurally prevents client-side calculation logic.
- There is a per-language toolchain to maintain (uv / npm).
- The Python ecosystem is ready for M2 data work and future ML.

## Alternatives considered

- *TypeScript end-to-end (Fastify + Zod + decimal.js):* one language, but money needs a third-party library, the ML path is weaker, and shared code makes client-side recomputation tempting. Rejected by the product owner.
- *Native mobile apps:* deferred. PWA first (product owner, 2026-12-03).
