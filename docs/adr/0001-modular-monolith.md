# ADR-0001 — Modular monolith with layered backend and separate web client

**Status:** Proposed. Direction approved by the product owner on 2026-12-03; this text awaits final M0 approval.

## Context

The MVP is one user journey: evaluate a carpool offer. It needs a deterministic calculation engine, optional external data (routing, vehicles, energy prices from M2) and a responsive client. The team is small. CLAUDE.md §7 forbids premature microservices and infrastructure.

## Decision

- **One deployable backend service** with four internal layers and a strict dependency direction:

  ```
  api  ──►  application  ──►  domain
                 │
                 └──►  ports (interfaces)  ◄──  adapters
  ```

  - `domain`: pure and deterministic. Units, money, consumption, sharing, estimate, explanation codes. No I/O, clock, logging, framework or provider types. Takes the evaluation timestamp as input.
  - `application`: use cases (e.g. `EvaluateOffer`). It injects the clock, calls ports and maps errors.
  - `api`: HTTP (FastAPI), request/response models that mirror the contract, error mapping, limits.
  - `adapters`: provider integrations behind `ports` interfaces (M2), plus persistence if it is ever needed.
- **A separate static web client** (PWA) that talks to the backend only through the versioned HTTP contract.
- **The evaluation endpoint never calls external providers.** Lookups (route, vehicle, energy price) are separate endpoints (M2). The client shows their results to the user, who confirms or edits them before evaluating. This keeps evaluation deterministic and fully usable with manual input.
- Dependency rules are enforced by an import-linter check in CI (M1).

## Consequences

- The calculation engine can be tested and verified without HTTP or providers.
- A provider outage can only degrade lookups. It can never break evaluation.
- Splitting into services later is possible along the port boundaries, but nothing anticipates it.
- Evaluation provenance claims come from the client (see ADR-0005 and risk R-06).

## Alternatives considered

- *Evaluation endpoint calls providers itself:* simpler for the client, but it couples evaluation latency and failure to providers and makes results non-reproducible. Rejected.
- *Microservices (calculation, data, gateway):* no demonstrated need. Rejected.
- *Full-stack framework with server components (e.g. Next.js):* blurs the client/server boundary that keeps calculations on the server. Rejected.
