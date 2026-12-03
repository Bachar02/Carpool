# Contract fixtures

**Owner:** Agent 1 (contract). Agent 5 verifies the values independently. Changes follow the contract-change process in [docs/engineering/testing-and-integration.md](../../docs/engineering/testing-and-integration.md) §5.

These fixtures are the **normative** examples of [calculation-spec.md](../../docs/domain/calculation-spec.md) §15. They are **synthetic test data, not real-world data** (`"synthetic": true`). Prices and vehicles are illustrative, and `provider_id: "mock_router"` is a mock.

Values were generated with exact rational arithmetic, independently of any implementation. The full expected responses were validated against `contracts/openapi.yaml`.

Consumers:

- Backend API tests (Agent 3) send each `request` and assert the response.
- Independent verification (Agent 5) recomputes `expected` with a separate oracle.
- The frontend mock server and component tests (Agent 2) replay them.

## Files

| Prefix | Meaning |
|---|---|
| `e01`–`e22` (except `e06`) | HTTP 200. `expected` is the **complete response body**. |
| `e06`, `x01`–`x16` | HTTP 422 validation cases, one or more per error code and precedence rule (calculation-spec §5.4) |

## Format

| Field | Meaning |
|---|---|
| `id`, `title`, `spec_ref`, `synthetic` | Identification |
| `evaluated_at` | Fixed evaluation timestamp. The clock is injected, so tests are deterministic. |
| `request` | Request body (intentionally invalid for 422 fixtures) |
| `expected_status` | HTTP status |
| `expected` | 200: the response body, compared with **exact JSON equality** (strings including trailing zeros; arrays in order). 422: `status` and `code` must match exactly, and `errors` must equal the expected set of `{pointer, code}` pairs (order not significant). `type`, `title`, `detail` and `params` are not asserted. |

Note: `x02` contains a trailing newline inside a JSON string (`"350\n"`) on purpose.
