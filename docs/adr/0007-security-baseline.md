# ADR-0007 — Web and API security baseline

**Status:** Proposed (M0, from Agent 5 review Q-15/Q-25); awaits final M0 approval.

## Context

The MVP exposes unauthenticated endpoints and a public web client. CLAUDE.md §15 requires secure communication, input validation, secret protection and dependency review. The first M0 draft left these implicit.

## Decision

1. **Same-origin deployment.** The API is served under `/api` on the client's origin. **No CORS headers are sent**, so cross-origin browser calls are denied. In local development the Vite dev server proxies `/api` to the backend; the backend does not enable CORS for development.
2. **HTTPS only** in staging and production. HTTP redirects to HTTPS at the edge, and HSTS is set.
3. **Security headers** on all responses:
   - `Content-Security-Policy` (default-src 'self'; no inline scripts; connect-src 'self'), `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`, `Permissions-Policy` (deny geolocation until a feature needs it), `frame-ancestors 'none'`.
   - API responses also send `Cache-Control: no-store`.
4. **Request limits:**
   - The 16 KiB body limit is enforced *while reading*, including chunked bodies, before JSON parsing.
   - Server read/header/idle timeouts are set to bound slow-client attacks. Values are chosen with hosting in M5.
5. **Rate limiting** is in place before any public deployment, including a public staging environment (risk R-07). Provider-backed lookups (M2) also get per-provider call quotas.
6. **Secrets** live only in server environment variables, validated at startup, and are never logged, returned or bundled into the client.
7. **Supply chain:** lockfiles are committed (`uv.lock`, `package-lock.json`). `pip-audit` and `npm audit --omit=dev` run in the quality gates; high or critical findings block a milestone exit. A secret scanner runs before commits (tool chosen in M1 with justification).
8. **Request ids** are generated server-side (ADR-0005).

## Consequences

- There is a small amount of middleware to write and test in M1. Each control has an automated test.
- Same-origin hosting constrains M5 hosting options slightly, which is acceptable.

## Alternatives considered

- *Permissive CORS for flexibility:* no consumer needs it. Rejected.
