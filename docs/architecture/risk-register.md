# Technical Risk Register

**Owner:** Agent 1. Reviewed at each milestone exit.

| ID | Risk | Impact | Likelihood | Mitigation | Owner | Status |
|---|---|---|---|---|---|---|
| R-01 | No free, licensed, global fuel-price source. Manual entry becomes the primary path in most countries. | Medium (UX friction) | High | Design the M3 UX around fast manual price entry. Agent 4 documents per-country availability in M2. | Agent 4 / Agent 2 | Open |
| R-02 | Vehicle consumption data exists mainly for US (EPA) and EU (EEA) markets. | Medium | High | `consumption_basis` lets users supply their own figure. Category defaults only with a cited source. | Agent 4 | Open |
| R-03 | Uncertainty bands (approved by the product owner on 2026-12-03) and plausibility bounds (approved 2026-12-03, spec §5.6) are not empirically validated. | Medium (trust) | Medium | Disclosed in every result (`consumption_band` assumption). Versioned methodology. Revisit with real data. | Agent 1 / product owner | Open |
| R-04 | Free routing/geocoding services have usage policies that forbid production load (e.g. public Nominatim/OSRM demo servers). | High for M2 | High | Evaluate hosted free tiers and self-hosting cost in M2. Paid plans need product-owner approval. Manual distance always available. | Agent 4 | Open |
| R-05 | Two-language stack: contract drift between Pydantic models and OpenAPI. | Medium | Medium | Contract response validation tests; generated TS types checked in CI. | Agent 5 / Agent 1 | Mitigated by design |
| R-06 | Client-asserted provenance (`source.kind = provider`) could be forged. | Low now (results not shared) | Low | Accepted for MVP (ADR-0005). Server-attested provenance required before results are shareable or stored. | Agent 1 | Accepted |
| R-07 | Abuse / cost exposure once provider lookups exist (unauthenticated endpoints). | Medium | Medium | Rate limiting, request size limits, provider-call quotas (ADR-0007). **No public deployment, including staging, before rate limiting exists.** | Agent 3 / Agent 5 | Open |
| R-08 | Users read `above_range` as "this driver is overcharging". | High (trust, fairness) | Medium | Neutral codes, mandatory display of exclusions and confidence (spec §10.3). UX copy review by Agent 5. | Agent 2 / Agent 5 | Open |
| R-09 | The local machine has Python 3.9 (not supported). | Low | Certain | uv pins Python 3.13 per project. | Agent 3 | Mitigated |
| R-10 | Rounded parts don't visibly sum to rounded totals, confusing users. | Low | Medium | Headline ranges plus a note in the breakdown UI. Never recompute in the client. | Agent 2 | Open |
| R-12 | Inexact intermediate arithmetic flips headline ranges or comparison labels at rounding boundaries (review Q-01). | High | Certain with 28-digit `Decimal` | Exact `Fraction` arithmetic in the domain (ADR-0003); boundary fixtures E17–E19; oracle comparison on boundary inputs. | Agent 3 / Agent 5 | Mitigated by design |
| R-13 | The comparison's tolerance varies with magnitude (decade-edge rounding), so similar trips in different currencies can receive different labels (review Q-07). | Medium (fairness) | Medium | Accepted by the product owner (decision D3, 2026-12-03); disclosed in spec §9.2 and §10.2. | Product owner / Agent 1 | Accepted |
| R-11 | Plug-in hybrids are common in some markets but mixed-mode trips are unsupported. | Low–Medium | Medium | Documented limitation; the user picks one energy mode. A liquid official rating below 2 L/100 km gets the explanatory warning `official_rating_below_typical_range` without a confidence cap (spec D11). Without a powertrain field this also applies to any non-PHEV vehicle with such a rating (flagged to the product owner). Revisit post-MVP. | Agent 1 | Accepted |
