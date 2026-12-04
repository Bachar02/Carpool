# Product direction: route-first contribution estimation

Source: product-owner instruction of 2026-12-04, condensed by Agent 1. Every agent reads this.
Where it differs from PRODUCT_BRIEF.md, this document wins (CLAUDE.md §2: owner instructions first).

**The journey is the input. The vehicle and route determine the estimated energy consumption. The
application calculates and explains the contribution.** This is not a fuel-cost calculator.

## Experience
Departure and destination with autocomplete; routes on a map; choose among alternatives; distance,
duration and available road characteristics retrieved automatically; vehicle selected (make, model,
year, variant, energy type) with reference consumption retrieved; regional energy-price reference
where reliable (source and date shown, override allowed); occupants and advertised price; a clear,
explained result. Manual distance, consumption and price remain as fallbacks, never the primary path.
The user never needs to know the distance beforehand.

## Calculation
Route characteristics (urban/motorway share, speed, elevation, traffic) should progressively
influence the estimate, only as far as the data supports, with honest uncertainty. The M1 engine,
exact arithmetic and backend-only calculation are preserved. Established calculation assumptions are
not changed silently: a methodology change is proposed to the product owner first.
Keep energy cost, additional expenses, total included cost and suggested contribution distinct.
Never imply a "guaranteed fair price" or dishonesty. Support petrol, diesel, electric, hybrid and
plug-in hybrid; keep the PHEV safeguards; Q-80/Q-81 go to the pre-M3 decision.

## Data and providers
Free/open providers preferred; no paid subscription or cost without approval. Provider
abstractions, normalization, provenance, freshness, uncertainty. Sourced, user-provided, default and
unavailable values are clearly distinguished. No fake or mock data presented as real. No silent
currency conversion. Do not pretend an integration exists. Usable when providers are down.

## Global
International by design (currencies, units, locales, RTL, varying coverage). Tunisia is an
important early test market, never a constraint on the architecture.

## Next demonstrable milestone
Redesigned mobile-first PWA landing and estimation; origin/destination autocomplete; route on a map;
retrieved distance and duration; first vehicle selection; real backend calculation; clear result.
Deliver: local URL, startup commands, screenshots, what works, what is fallback, what is next.

## Authority
Allowed: ordinary technical decisions, free provider choice, refactoring, contract/test/doc updates,
local branches and commits under the owner's identity with no AI attribution.
Not allowed without approval: costs, push, merge into main, history rewrites, identity changes.
No unnecessary database or microservices. Security, privacy and validation standards stay.
