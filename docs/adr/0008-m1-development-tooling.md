# ADR-0008 — M1 development tooling additions

**Status:** Accepted (Agent 1, 2026-12-04, at M1 start as required by M1 plan §6). Reversible engineering decision within ADR-0002; no product, cost or licensing impact.

## Context

ADR-0002 (Accepted) lists the stack but not every tool the M1 gates need: branch coverage for the 100 % domain gate, an HTTP client for FastAPI's `TestClient`, a YAML/JSON-Schema toolchain for contract conformance, an ASGI server, and the secret scanner that ADR-0007 left "chosen in M1". Accepted ADRs are immutable, so the additions are recorded here.

## Decision

| Tool | Scope | Why | Licence |
|---|---|---|---|
| **uvicorn** | runtime | ASGI server for FastAPI. Its default access log is disabled (ADR-0005). | BSD-3 |
| **coverage.py** (`coverage[toml]`) | dev | Branch coverage; the M1 gate is 100 % branch coverage of `carpool_eval.domain`. Used directly, not through a pytest plugin, to keep one fewer dependency. | Apache-2.0 |
| **httpx** | dev (runtime from M2) | Required by FastAPI/Starlette `TestClient`. ADR-0002 already selects it for M2 provider calls. | BSD-3 |
| **PyYAML**, **jsonschema** (+ type stubs) | dev | Agent 5's contract-conformance tests load `contracts/openapi.yaml` and validate responses against its Draft 2020-12 schemas. Not imported by application code. | MIT |
| **detect-secrets** 1.5.0, run via `uvx` (pinned) | repository gate | Secret scan of tracked files before commits (ADR-0007 §7). Pure Python, runs on Windows/macOS/Linux without a separate binary, no lockfile entry because it is not a project dependency. | Apache-2.0 |
| **openapi-spec-validator**, run via `uvx` | gate | OpenAPI document validation (M1 plan §6); no runtime dependency. | Apache-2.0 |

Conventions fixed at the same time:

- `uv` manages Python 3.13 and `backend/uv.lock`; `uv sync` is the only install step.
- `ruff` (lint + format), `mypy --strict` over `src` and `tests`, `import-linter` with the ADR-0001 layer contracts in `backend/pyproject.toml`.
- pytest treats warnings as errors; Hypothesis uses a `ci` profile with `derandomize=True` (testing doc §2).
- A test asserts that no `float` appears in the domain (calculation-spec §3.2); ruff cannot ban a builtin.

## Consequences

- All gates run locally with free tools; nothing needs a paid service or account.
- `detect-secrets` scans only git-tracked files; files must be staged before the scan is meaningful.
- Alternatives remain open: gitleaks (a Go binary) could replace detect-secrets in CI later without code changes.

## Alternatives considered

- *pytest-cov:* convenient, but an extra plugin over coverage.py with no benefit here.
- *gitleaks:* widely used, but needs a platform binary download outside the Python toolchain; reconsider when CI is chosen (M5).
- *openapi-core for contract tests:* heavier, and its regex semantics would still need overriding for full-match patterns (testing doc §2).
