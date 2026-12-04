# Architecture Overview

**Owner:** Agent 1. **Status:** approved direction; M1 implementation in progress. The backend layers, `ports/` stubs and the frontend scaffold exist; `adapters/` is empty until M2. The folders below are the target structure.

Decisions: [docs/adr/](../adr/README.md). Calculations: [calculation-spec.md](../domain/calculation-spec.md). Contract: [openapi.yaml](../../contracts/openapi.yaml).

## 1. System context

```
          ┌──────────────┐  HTTPS / JSON (contract v1)  ┌───────────────────────────┐
 User ───►│ Web client   │ ───────────────────────────► │ Backend API (FastAPI)     │
          │ React PWA    │ ◄─────────────────────────── │ single deployable         │
          └──────────────┘                              └─────────────┬─────────────┘
                                                                      │ M2 only, via adapters
                                                     ┌────────────────┼─────────────────┐
                                                     ▼                ▼                 ▼
                                               Routing/geocoding  Vehicle data   Energy prices
                                               (free/OSM-based    (e.g. public   (where a free,
                                                candidates)        datasets)      licensed source exists)
```

- Evaluation works with **manual inputs only**. Providers are optional enrichment (M2).
- All provider calls are server-side, so keys never reach the client.

## 2. Backend layers and dependency rule

See ADR-0001. Allowed imports point inward only:

| Layer | May import | Must not import |
|---|---|---|
| `domain` | stdlib only (`fractions`, `decimal` for output formatting, `dataclasses`, `enum`, `datetime` types) | FastAPI, Pydantic, httpx, logging, file or network I/O, `adapters`, `application`, `api` |
| `application` | `domain`, `ports` | `api`, concrete `adapters` |
| `ports` | `domain` | everything else |
| `adapters` | `ports`, `domain`, httpx | `api`, `application` |
| `api` | `application`, `domain` (types for mapping) | concrete `adapters` (wired in `main`) |
| `main` (composition root) | all | — |

The import-linter configuration enforces these rules from M1.

### Evaluation request flow

1. `api` enforces the body limit while reading, parses JSON, and validates in strict mode (unknown fields, types, full-string decimal patterns) following the phase order of calculation-spec §5.4. Errors become problem+json.
2. `api` maps to domain value objects (`Quantity`, `Money`, `ConsumptionReference`, `Occupancy`…). Decimal strings become exact `Fraction`s.
3. `application.EvaluateOffer` injects the clock (`evaluated_at`) and the currency table, then calls the pure domain function.
4. `domain` returns an `Evaluation`: exact values plus the formatted detail and presented strings (calculation-spec §9, `domain/presentation.py`), explanation codes and confidence.
5. `api` serializes the already-formatted strings per the contract. It never rounds.

The currency table (`backend/data/iso4217.csv`) is read once by `main` at startup and injected. The domain performs no I/O.

## 3. Repository structure and ownership

| Path | Owner | Contents |
|---|---|---|
| `CLAUDE.md`, `PRODUCT_BRIEF.md`, `AGENT_TEAM.md` | Product owner (Agent 1 may edit with approval) | Source-of-truth docs |
| `README.md` | Agent 1 | Entry point, setup (when code exists) |
| `contracts/openapi.yaml` | **Agent 1** | API contract |
| `contracts/fixtures/` | **Agent 1** (values verified by Agent 5) | Canonical examples |
| `docs/adr/`, `docs/architecture/` | **Agent 1** | Decisions, overview, risk register |
| `docs/domain/` | **Agent 3** from M1 (drafted by Agent 1 in M0; contract-affecting changes need Agent 1; pricing semantics need the product owner) | Calculation spec |
| `docs/engineering/` | **Agent 5** (collaborator: Agent 1 for the integration workflow) | Testing and integration conventions |
| `docs/data/` (M2) | **Agent 4** | Provider evaluations, source register, coverage |
| `docs/reviews/` | **Agent 5** | Review findings, release readiness |
| `backend/pyproject.toml`, `backend/uv.lock` | **Agent 3** | Backend deps (Agent 4 requests additions) |
| `backend/src/carpool_eval/domain/` | **Agent 3** | `numbers.py`, `units.py`, `money.py`, `currency_table.py`, `inputs.py`, `sharing.py`, `estimate.py`, `presentation.py`, `explanations.py`, `evaluation.py`, `reference.py`, `limits.py`, `validation.py`, `errors.py` (consumption bands live in `limits.py`; the planned `consumption.py` was not needed) |
| `backend/src/carpool_eval/application/` | **Agent 3** | Use cases |
| `backend/src/carpool_eval/api/` | **Agent 3** | Routes, request/response models, problem mapping |
| `backend/src/carpool_eval/ports/` | **Agent 1** (interfaces) | Provider interfaces (M2) |
| `backend/src/carpool_eval/adapters/` | **Agent 4** | `routing/`, `vehicles/`, `energy_prices/` (M2) |
| `backend/src/carpool_eval/config.py`, `main.py` | **Agent 3** | Settings validation, composition root |
| `backend/data/iso4217.csv` | **Agent 4** (provenance), consumed by Agent 3 | Currency minor units, with source and date |
| `backend/tests/unit/`, `backend/tests/api/` | **Agent 3** | Domain and API tests |
| `backend/tests/adapters/` | **Agent 4** | Adapter tests (recorded/mock responses, clearly labeled) |
| `backend/tests/verification/`, `backend/tests/contract/` | **Agent 5** | Independent oracle, contract conformance |
| `frontend/` (all) | **Agent 2** | App, components, i18n, generated API types |
| `frontend/src/api/generated/` | Generated (owned by Agent 1's contract) | Never hand-edited |
| `e2e/` | **Agent 5** (collaborator: Agent 2) | Playwright journeys, axe checks |

Changing a file outside your ownership requires coordination through Agent 1 (AGENT_TEAM §9).

## 4. Configuration

- Twelve-factor style: environment variables, validated at startup by `config.py` with actionable error messages.
- `backend/.env.example` documents every variable (M1). Real `.env` files are git-ignored.
- **Methodology constants are code, not config** (calculation-spec §14).
- Environments: `local` (manual and mock data), `test` (fixtures, no network), `staging` and `production` (defined in M5).

## 5. Observability (proportionate)

- Structured JSON logs (ADR-0005 policy). The server's default access log is disabled. A server-generated request id is returned in `X-Request-Id`.
- Security baseline (CORS, headers, limits, supply chain): ADR-0007.
- `/health` liveness. Readiness and metrics are added with hosting in M5.
- Provider adapters (M2) log the outcome category (`ok`, `timeout`, `rate_limited`, `bad_response`) and latency, never queries.

## 6. M2 extension points (reserved, not specified yet)

- Route, vehicle and energy-price lookups: to be specified in an M2 contract revision after Agent 4's provider research. Any lookup carrying place names uses POST (ADR-0005).
- M2 must de-duplicate provider-supplied tolls against user-entered ones (calculation-spec §12).
- `consumption_basis: category_typical` (vehicle-category defaults) needs a cited data source before use.
- PostgreSQL only if vehicle reference data cannot be served from versioned files. That needs a new ADR.
