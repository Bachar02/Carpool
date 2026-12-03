# Global Carpool Price Transparency (working name TBD)

An independent, internationally usable carpool price evaluator. It estimates trip energy cost and an indicative per-passenger contribution, explains its assumptions, and compares them with an advertised price using neutral language.

## Status

**Milestone M0 (architecture, specifications, contracts):** closed on 2026-12-03 (see [docs/reviews/M0-review-resolution.md](docs/reviews/M0-review-resolution.md)). **M1 (core domain and calculator)** is authorized and starting. No application code exists yet. Nothing described in the documents below is implemented.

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
| [contracts/openapi.yaml](contracts/openapi.yaml) | API contract (v1, draft) |
| [contracts/fixtures/](contracts/fixtures/README.md) | Canonical worked examples |
| [docs/engineering/testing-and-integration.md](docs/engineering/testing-and-integration.md) | Testing conventions and workflow |
| [docs/reviews/](docs/reviews/) | Independent review findings |
| [docs/plans/M1-execution-plan.md](docs/plans/M1-execution-plan.md) | Proposed M1 plan (not started) |

## Setup

Setup instructions will be added when the backend (M1) and frontend (M3) exist. Planned toolchain: Python 3.13 via uv, Node.js 22 LTS.
