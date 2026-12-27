# M4a (trust and languages): decisions of the technical lead

**Date:** 2026-12-09. **Branch:** `m4/trust-and-i18n` from `feature/route-prediction` at a628aba.
On 2026-12-09 the product owner delegated these decisions to the technical lead ("decide as you
recommend"). The hard limits are unchanged: no push or merge, no paid service, no AI attribution,
and unvalidated model output is never presented as reliable. The owner may reverse any decision.

## Prediction (details in ADR-0011 amendment 2)

| Decision | Reason |
|---|---|
| Keep the range gate; rating-based headline; no verdict from the predicted figure | The model is supported only on short urban trips (evaluation report, review PR-01) |
| The predicted figure is evaluated as `official_rating` (band -10/+20 %), with no advertised price, and always shown with Low confidence | It is the rating times a route factor; its error against ratings was never measured (re-review RR-02) |
| French ratings use the WLTP upper bound | Cautious for drivers: real use is usually above WLTP |
| Hybrid stays withheld | It is worse than ignoring the route on faster and longer trips |
| PR-13 stays a documented limitation | The raw VED data is not available to quantify it |

## Place search and routes (bugs of 2026-12-05)

| Decision | Reason |
|---|---|
| Place search takes an optional `near` coordinate (lookup contract 0.2.0), sent by the app as the journey's other end, and passed to Photon as a soft location bias | The cause of the wrong "Ariana" result was provider ranking: in English Photon ranks the Ariana governorate boundary first, and its point lies about 12 km north of the town. A bias near La Marsa ranks the town first (probed 2026-12-09). A country filter was rejected: it would break cross-border trips |
| Administrative boundaries are ranked after other places | A boundary's point represents the whole area, not a place to start a trip; it stays available lower in the list |
| Alternative routes are traced too (road mix and speeds), within the existing 8 s enrichment budget; the UI says when the mix was not retrieved | The cause of the missing bars was the adapter skipping alternatives by design. The live alternative for Ariana to La Marsa traced cleanly (27.7 km, all edges with speeds). Cost: one more request to the volunteer service per alternative |

## Languages

| Decision | Reason |
|---|---|
| English, French and Modern Standard Arabic; language from `?lang=`, then the saved choice (local storage, a UI preference only), then the browser | Tunisian and French users first; no account needed to keep the choice |
| Arabic numbers use Western digits (`ar-u-nu-latn`) | Usual in the Maghreb, the first Arabic-speaking market |
| Place search in Arabic uses Photon's `default` language (local names) | The public Photon server rejects `ar` |
| Decimal inputs keep the dot in every language | "1,500" is ambiguous between 1.5 and 1500; the rule is stated in each language. To revisit with a locale-aware parser and tests |
| Translations are marked unreviewed in the README | No native speaker has checked them |

## Data

| Decision | Reason |
|---|---|
| EU and US prices refreshed to 2026-12-07; refresh stays a manual, offline script | No fetching on the user's path; sources change weekly |
| Tunisian prices stay at the 2022-11-24 effective date and keep being flagged as possibly outdated | The ministry still publishes nothing newer; no official dated statement confirms they apply today. Never guess a price |
| The rating-gap study changes nothing | The licence could not be read on the primary source (EEA hosts 503/504, JRC hosts refused), so condition 1 of the pre-registered criterion is not met. Retry when the hosts answer |

## Later owner decision: hosting costs (not decided, nothing bought)

Figures as retrieved by Agent 4 on 2026-12-04 ([provider research](../data/research/prediction-datasets-and-providers.md) §2.2); not re-checked.

| Option | Free allowance | Paid | Notes |
|---|---|---|---|
| Public FOSSGIS Valhalla and Photon (current) | Free, 1 request/s shared, fair use | n/a | Not allowed as a substantial part of a commercial offering; revocable |
| Self-hosted Valhalla, Photon, tiles | n/a | Server cost **not researched** | No licence obstacle (ODbL attribution); operations burden |
| Mapbox Directions | 100,000 requests/month | $2.00 per 1,000 | Terms not reviewed |
| TomTom Routing | 20,000 requests/month | Rates not shown | Storage and map-mixing terms not reviewed |
| Google Routes | 5,000 to 10,000 events/month by tier | $5 to $15 per 1,000 | Cannot be shown on our MapLibre map; forbids use for model training or validation |

Recommendation: keep the public services for development and demos; before any public launch,
price a small self-hosted server against Mapbox for the expected traffic.
