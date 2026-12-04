# ADR-0009 — M1 amendments: TestClient HTTP library and API response CSP

**Status:** Accepted (Agent 1, 2026-12-04). Amends ADR-0008 (test tooling) and refines ADR-0007 §3 for API responses. Reversible; no product, cost or licensing impact.

## Context

1. ADR-0008 lists **httpx** as the dev dependency behind FastAPI's `TestClient`. Starlette 1.10 (installed with FastAPI 0.165) deprecates httpx for its test client and requires **httpx2**, the successor maintained by the Pydantic organisation (github.com/pydantic/httpx2, BSD-3). Our pytest configuration turns warnings into errors, so the deprecation fails the suite.
2. ADR-0007 §3 gives one Content-Security-Policy (`default-src 'self'; connect-src 'self'; no inline scripts`) written for the web client's HTML. API responses are JSON, never documents.

## Decision

1. Replace the dev dependency **httpx** with **httpx2** for `TestClient`. ADR-0002's choice of an HTTP client for M2 provider calls is re-evaluated when M2 starts (httpx or httpx2), not now.
2. API responses send the strictest policy: `Content-Security-Policy: default-src 'none'; frame-ancestors 'none'; base-uri 'none'`, plus `X-Frame-Options: DENY` and `Cross-Origin-Resource-Policy: same-origin` alongside the ADR-0007 headers. The web client's HTML keeps the ADR-0007 policy, delivered as a header by the host (M5).

## Consequences

- One test-only dependency changes; no runtime code depends on either library.
- The API header policy is stricter than ADR-0007 required and is asserted by API tests.
