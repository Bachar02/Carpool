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
| `e01`–`e31` (except `e04`, `e06`) | HTTP 200. `expected` is the **complete response body**. |
| `e04`, `e06`, `x01`–`x23` | HTTP 422 validation cases, one or more per error code and precedence rule (calculation-spec §5.4). `e04` (zero distance) became a 422 with decision D10; its ID is kept so the E-series stays stable. |
| `r01` | Expected `GET /v1/reference` body (see below). |

## Format

| Field | Meaning |
|---|---|
| `id`, `title`, `spec_ref`, `synthetic` | Identification |
| `evaluated_at` | Fixed evaluation timestamp. The clock is injected, so tests are deterministic. |
| `request` | Request body (intentionally invalid for 422 fixtures) |
| `expected_status` | HTTP status |
| `expected` | 200: the response body, compared with **exact JSON equality** (strings including trailing zeros; arrays in order). 422: `status` and `code` must match exactly, and `errors` must equal the expected set of `{pointer, code}` pairs (order not significant). `type`, `title`, `detail` and `params` are not asserted. |

Additional notes:

- `e26` omits `additional_expenses` from the request; the response echoes it as `[]`.
- `r01` has no `request`. `expected` is the full `ReferenceData` body except `currencies`, which holds a placeholder string because the list depends on the injected ISO 4217 table (owned by Agent 4). Tests assert that every entry of `expected_currencies_subset` is present with the stated minor units and that no code in `excluded_currencies` appears. All other fields are compared with exact JSON equality.
- `x02` contains a trailing newline inside a JSON string (`"350\n"`) on purpose.
