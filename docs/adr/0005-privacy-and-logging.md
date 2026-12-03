# ADR-0005 — Stateless evaluation, privacy and logging

**Status:** Proposed. Direction approved by the product owner on 2026-12-03; this text awaits final M0 approval.

## Context

Origins, destinations and travel times are personal location data. CLAUDE.md §15 requires data minimization, no unnecessary trip history and server-side secrets.

## Decision

1. **No accounts and no persistence of evaluations** in the MVP. `POST /v1/evaluations` is stateless.
2. **The evaluation request contains no addresses or coordinates.** Only distance, vehicle consumption, prices and occupancy. Place names enter the system only through the M2 route-lookup endpoint.
3. **Logging policy:**
   - Logs are structured JSON with request id, route template, status, latency and error code.
   - **Never logged:** request or response bodies, addresses, coordinates, place names, IP addresses beyond what rate limiting transiently needs, provider credentials.
   - Validation errors log the pointer and code only, never the value.
   - The server's default access log (e.g. uvicorn's, which records client IP and the full request line) is **disabled** and replaced by the structured request log above. A test asserts that log lines contain no query string, body or IP address.
   - Any endpoint that carries place names (M2 route lookup) uses **POST**, so locations never appear in URLs, logs or proxy caches. Agent 5 verifies this.
   - The request id is **generated server-side**. A client-supplied `X-Request-Id` is never logged as-is.
4. **No analytics, tracking or third-party scripts** in the client without a separate product-owner decision.
5. **Provider credentials live only in server environment configuration.** They are validated at startup and never sent to the client.
6. **Client storage:**
   - *Local storage* may hold only unit and locale preferences.
   - Unsubmitted form state may be kept in *session storage* (cleared when the tab closes) to preserve input after recoverable failures.
   - **Origins, destinations and other place names are never persisted** on the device, not even in session storage. They are excluded from saved form state and held only in memory.
   - No evaluation history is kept without a product-owner decision.
   - The user can clear stored preferences.
7. **Provenance is trusted from the client in v1.** Results are neither stored nor shared, so a forged provenance claim only misleads its author. If results ever become shareable or stored, provenance must be server-attested (e.g. a signed lookup token) via a new ADR.

## Consequences

- There is no personal-data retention policy to operate in the MVP.
- Debugging relies on request ids and error codes rather than payloads. Fixtures reproduce issues.
- Rate limiting needs a transient client identifier. The implementation is chosen with hosting in M5 (risk R-07).

## Alternatives considered

- *Storing evaluations for analytics:* no validated need, privacy cost. Rejected for MVP.
