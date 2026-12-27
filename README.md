# Global Carpool Price Transparency (working name TBD)

An independent, internationally usable carpool price evaluator. It estimates trip energy cost and an indicative per-passenger contribution, explains its assumptions, and compares them with an advertised price using neutral language.

## Status

- **M0 (architecture, specifications, contracts):** closed on 2026-12-03 ([resolution](docs/reviews/M0-review-resolution.md)).
- **M1 (core domain and calculator):** implementation complete. Product-owner decisions are pending before M3 ([exit report](docs/reviews/M1-exit-report.md)). The backend evaluation engine and API (`POST /v1/evaluations`, `GET /v1/reference`, `GET /health`) and the frontend scaffold exist. Lookup endpoints are described below.

- **Route-first preview (branch `ui/evaluation-flow`):** place search, routes on a map, vehicle selection (US and French datasets), reference energy prices and the estimate work locally ([direction](docs/product/route-first-direction.md), [providers](docs/adr/0010-route-first-lookups.md)). Search and routing use free public services that are not approved for public deployment. Manual entry remains available.

- **Consumption prediction (experimental, API only):** `POST /v1/predictions` adjusts a petrol car's official rating for the route's average speed. It gives a figure only for trips like those it was tested on (up to 20.1 km, average speed 13.1 to 87.9 km/h), and none for hybrid, diesel and electric cars. Its error against official ratings has not been measured. The web app no longer uses it ([ADR-0011](docs/adr/0011-consumption-prediction.md), [ADR-0012](docs/adr/0012-realistic-consumption.md)).

- **M4a, trust and languages (branch `m4/trust-and-i18n`):** the app is available in English, French and Arabic (right to left), with a language switcher in the header (`?lang=fr` or `?lang=ar` opens a language directly). EU and US reference prices are from the week of 2026-12-07; the Tunisian regulated prices are still those effective 2022-11-24, the latest the ministry publishes, and are shown as possibly outdated. Prediction decisions are recorded in [ADR-0011 amendment 2](docs/adr/0011-consumption-prediction.md). The project's own rating-to-real-world gap study could not run (licence not confirmed on the source; [study](docs/ml/rating-gap-study.md)).

- **Realistic consumption and new interface (branch `feature/realistic-engine-and-redesign`):** methodology 1.1.0. WLTP ratings are corrected by the average gap to real use published by the European Commission (petrol, diesel) and TNO (electric), and matched to the speeds of the chosen route where the four WLTP phases are known. A toll route with no toll entered is flagged as incomplete. Household electricity prices from Eurostat can be suggested. The averages describe many cars, not one; the driver's own measured figure stays the best input ([ADR-0012](docs/adr/0012-realistic-consumption.md)). The interface was redesigned.

> **Translations not reviewed.** The French and Arabic texts were written without review by a native speaker. Until a person checks them, treat their wording as provisional; the English text is the reference.

## Run the app locally

Use two terminals. Prerequisites are under [Setup](#setup).

```sh
# terminal 1: the calculation API on http://127.0.0.1:8000
cd backend
uv sync
uv run python -m carpool_eval

# terminal 2: the web app on http://127.0.0.1:5173 (calls the API through /api)
cd frontend
npm ci
npm run dev
```

Open http://127.0.0.1:5173/. Place search, routing and map tiles need internet access. If the API is not running, the page says it cannot reach the evaluation service and offers a retry.

## Documents

| Document | Purpose |
|---|---|
| [CLAUDE.md](CLAUDE.md) | Engineering rules and agent instructions |
| [PRODUCT_BRIEF.md](PRODUCT_BRIEF.md) | Product vision and MVP scope |
| [AGENT_TEAM.md](AGENT_TEAM.md) | Agent roles and collaboration protocol |
| [docs/architecture/overview.md](docs/architecture/overview.md) | Architecture, folder structure, ownership |
| [docs/architecture/risk-register.md](docs/architecture/risk-register.md) | Technical risks |
| [docs/adr/](docs/adr/README.md) | Architecture decision records |
| [docs/domain/calculation-spec.md](docs/domain/calculation-spec.md) | Formulas, rounding, edge cases, worked examples |
| [contracts/openapi.yaml](contracts/openapi.yaml) | API contract (v1.1.0) |
| [contracts/fixtures/](contracts/fixtures/README.md) | Canonical worked examples |
| [docs/engineering/testing-and-integration.md](docs/engineering/testing-and-integration.md) | Testing conventions and workflow |
| [docs/reviews/](docs/reviews/) | Independent review findings |
| [docs/plans/M1-execution-plan.md](docs/plans/M1-execution-plan.md) | Approved M1 plan |
| [docs/data/](docs/data/) | Data provenance and provider research (Agent 4) |
| [docs/domain/prediction-spec.md](docs/domain/prediction-spec.md) | Consumption prediction rules and when no figure is given |
| [docs/ml/](docs/ml/) | Model method and evaluation results |
| [contracts/predictions.openapi.yaml](contracts/predictions.openapi.yaml) | Prediction API contract |

## Setup

Prerequisites: [uv](https://docs.astral.sh/uv/) (it installs Python 3.13 for the project) and Node.js 22 LTS with npm. No accounts, keys or external services are needed.

### Backend (`backend/`)

```sh
cd backend
uv sync                                   # creates .venv with Python 3.13 and locked dependencies
uv run python -m carpool_eval             # serves http://127.0.0.1:8000 (no access log)
```

Configuration is optional for local use; see [backend/.env.example](backend/.env.example). Invalid settings stop startup with an actionable message.

Quality gates (run from `backend/` before every commit that touches backend code):

```sh
uv run ruff format --check
uv run ruff check
uv run mypy                               # strict, over src and tests
uv run lint-imports                       # layer rules (ADR-0001)
HYPOTHESIS_PROFILE=ci uv run coverage run -m pytest
uv run coverage report --include="src/carpool_eval/domain/*" --fail-under=100
uv run pip-audit
```

### Frontend (`frontend/`)

```sh
cd frontend
npm ci
npm run dev          # Vite on http://localhost:5173, proxying /api to the backend on :8000
npm run dev:mock     # same UI against the fixture-replaying mock API (no backend)
```

Quality gates: `npm run check` runs typecheck, lint, tests, the API type drift check, the production build and the mock-marker scan of `dist/`. Run `npm audit --omit=dev` separately, because it needs the network. Details: [frontend/README.md](frontend/README.md).

### Repository gates (from the repository root)

```sh
uvx detect-secrets@1.5.0 scan             # results must be empty; scans tracked files
uvx openapi-spec-validator contracts/openapi.yaml
uvx openapi-spec-validator contracts/lookups.openapi.yaml
uvx openapi-spec-validator contracts/predictions.openapi.yaml
```

### Reference energy prices

Prices are refreshed by hand, never on a user's request: `python -I backend/scripts/refresh_energy_prices.py --download-dir <new empty dir>` downloads the EU, US and Tunisian sources and rewrites `backend/data/lookups/energy-prices.json`, refusing unexpected formats, older dates and an unannounced change of the Tunisian effective date. Details: [docs/data/lookup-snapshots.md](docs/data/lookup-snapshots.md).

### Model pipeline (`ml/`)

The app does not need it: the fitted model is committed in `backend/data/models/`. To run its tests: `cd ml && uv run pytest`. Reproducing the fit needs the VED dataset; see [ml/README.md](ml/README.md).
