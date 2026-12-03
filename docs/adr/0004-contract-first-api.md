# ADR-0004 — Contract-first API with OpenAPI as source of truth

**Status:** Proposed. Direction approved by the product owner on 2026-12-03; this text awaits final M0 approval.

## Context

Frontend and backend agents work in parallel (CLAUDE.md §11). FastAPI can *generate* OpenAPI from code, but then the contract follows the implementation instead of leading it.

## Decision

1. **`contracts/openapi.yaml` (OpenAPI 3.1) is authoritative.** Agent 1 owns it. Changes go through the contract-change process (docs/engineering/testing-and-integration.md §5).
2. **Backend conformance:** contract tests validate real responses (including error responses) against `contracts/openapi.yaml` for every fixture and for generated inputs. A test that the backend's generated OpenAPI matches the contract is not required; response validation is the gate.
3. **Frontend types** are generated from `contracts/openapi.yaml` and committed. CI regenerates them and fails on any difference.
4. **Fixtures** in `contracts/fixtures/` are shared by backend tests, independent verification and the frontend mock server.
5. **Versioning:** URL major version (`/v1`). `info.version` follows semver. Additive changes are minor; breaking changes need `/v2`. `contract_version` and `methodology_version` are returned in results.
6. **Errors:** RFC 9457 `application/problem+json` with a stable `code` and, for validation, `errors[{pointer, code, params}]`. FastAPI's default 422 shape is replaced. Error bodies never echo submitted values.
7. **Explanations are codes, not prose.** Assumptions, limitations, warnings and confidence factors use stable codes defined in calculation-spec §11.2. The client localizes them.
8. **Strictness:** unknown request fields are rejected; request bodies are capped at 16 KiB.
   - Pydantic runs in **strict mode**: no coercion of `2.0`, `"2"` or `true` to integers, and no numbers where decimal strings are expected.
   - Decimal strings must match the **whole string**: `"350\n"` and `" 350"` are rejected.
   - Python test harnesses must use full-match semantics (ECMA-262 `$` = end of input), not `re.match` with `$`.
9. **Validation precedence** follows calculation-spec §5.4, and every error code has a fixture (`x*.json`).
10. **Fixtures hold full expected responses.** A conforming backend must reproduce them exactly (calculation-spec §15).

## Consequences

- Agents can build against the contract before the backend exists.
- Some duplication: Pydantic models mirror the YAML. Contract tests catch drift.
- Code-based localization keeps the backend free of language concerns, and each new code requires frontend translations.

## Alternatives considered

- *Code-first (FastAPI-generated spec):* faster at first, but the contract would follow the implementation. Rejected.
- *GraphQL / RPC:* unnecessary for one evaluation call. Rejected.
