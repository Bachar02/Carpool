# ADR-0010 — Lookup providers, map tiles and place privacy

**Status:** Accepted for local development and demos (product-owner direction of 2026-12-04). Not
approved for public deployment. Amends ADR-0007 §3 and supplements ADR-0005.

## Decision
1. Place search (Photon), routing (FOSSGIS Valhalla) are called **only by the backend**, behind
   ports. Vehicle and energy-price references are committed dated snapshots. No keys, no costs,
   no database. Details: [provider research](../data/research/route-first-providers.md).
2. Lookups are separate endpoints (`contracts/lookups.openapi.yaml`). Evaluation stays stateless and
   unchanged, and never calls a provider.
3. Provider calls: HTTPS to configured hosts only, timeout, at most 1 request/s per provider,
   bounded response size, no redirects to other hosts, no retries on rate limit. Nothing cached on
   disk. **Outbound URLs and bodies are never logged** (they hold places). Each provider can be
   disabled by configuration; the app then offers the manual fallback.
4. Map tiles come from OpenFreeMap, fetched **by the browser**. The CSP gains that single origin in
   `connect-src` (plus `worker-src blob:` for MapLibre). `img-src` gains it plus `data:`/`blob:`.
   All other ADR-0007 rules stand. The map loads only once a route is to be drawn.
5. The interface states that typed places go to a third-party search and routing service through our
   server, and that the map provider sees the viewer's IP address and the area shown. Nothing is
   stored by us.
6. Road characteristics are displayed only. Using them in consumption is a methodology change that
   needs a product-owner decision.

## Before any public deployment (open)
FOSSGIS terms require an operator contact and restrict commercial use; Photon publishes no firm
limits. Choose self-hosting or another provider, publish a privacy notice, and add rate limiting
(R-07).
