# Route-first milestone review (Agent 5, 2026-12-04)

Scope: lookup endpoints and adapters, `contracts/lookups.openapi.yaml`, ADR-0005/0007/0010,
lookup snapshots and build script, frontend commit 1587bd7. The backend lookup code was reviewed as
uncommitted working-tree content.

## Verdict

No Critical or High finding is open **for local development and demos**. Public deployment is not
cleared: R1-04 and the ADR-0010 "before any public deployment" items would be High there.

## Findings

### R1-01 Medium: a country's currency and unit survive after its price is cleared
`clearReferencePrice` (`frontend/src/features/evaluation/form/formState.ts`) removes the amount,
date and provenance, but keeps `priceCurrency` and `pricePerUnit`. After applying the US reference
(USD per US gallon) and changing the departure to another country, an amount typed next is sent as
USD per US gallon. Both selects show it, but the user never chose either. Test: `it.fails` in
`reviewRouteFirstState.test.tsx`. Suggested: restore the previous or empty currency and unit.

### R1-02 Medium: one click relabels typed expense amounts into another currency
Expenses are sent in `form.priceCurrency` (`buildRequest.ts`). `applyPriceReference` changes it, so
a typed "10" TND toll becomes 10 EUR. The advertised price is protected (`keepsAdvertised`);
expenses are not. The card does warn ("switches the price and other expenses ... not converted"),
which is why this is not High. The warning appears even when there are no expenses, and nothing
marks the rows afterwards. Found by code reading. Suggested: confirm, or clear the expense amounts.

### R1-03 Medium: keyboard users cannot reach Retry or the popup fallback, and focus is lost
In `PlaceCombobox.tsx`, `onBlur` sets `open=false`, which unmounts the error popup. Tab from the
input moves focus towards "Try again", which is then removed. Reproduced in Chrome (built app and
dev server): one `.lookup-error` before Tab, none after, `document.activeElement` is `body`
(WCAG 2.1.1, 2.4.3). The same applies to the "no places found" fallback. The static "Enter the
distance yourself" link below the fields remains.

### R1-04 Medium (High before public use): one caller can use up the shared provider budget
There is no per-client limit. The 1 request/s limiter is global with a 2 s wait: of 8 simultaneous
searches, 3 succeed and 5 get 429 (test). A route lookup costs up to four upstream calls, and
concurrent lookups silently lose the avoid-motorways route or road mix. A looping client also sends
continuous traffic to the free public services under this server's address. A client abort does not
stop the server-side calls (code reading, not tested). Known as R-07 and in ADR-0010.

### R1-05 Medium: French consumption uses the upper bound of the published range without approval
`build_lookups.py` takes the WLTP maximum (for example Peugeot 208: 4.853 to 5.655, 5.655 used).
It is sent as `source.kind=provider`, basis `official_rating`. This raises the estimate, which
affects whether an offer is labelled "above". `docs/data/lookup-snapshots.md` says it needs a
product-owner decision, and it is already live. The variant label discloses it ("upper value").
Next: product owner decides (CLAUDE.md §10, pricing semantics).

### R1-06 Low: CSP for the built app is documented but configured nowhere
No server sends a CSP for the frontend. The comment in `frontend/index.html` still says
`connect-src 'self'`, which would block the map. The ADR-0010 policy itself works (see Verified).

### R1-07 Low: route parsing runs on the event loop
Synthetic measurement: a 2 MB polyline took 0.44 s to decode and 1.0 s to simplify. The 8 MiB cap
allows several seconds, during which every request (evaluations too) waits. Real long routes were
not measured.

### R1-08 Low: 2022 Tunisian price is offered with only its date
`observed_on` 2022-11-24 is shown and the evaluation warns about age after use. The suggestion card
has no staleness notice before use, and no current official confirmation exists. The Tunisian
source also has no licence statement.

### R1-09 Low: result can name a vehicle whose figures were replaced
After "Use my own figure" the user can change consumption and energy type, while the result still
says "Vehicle selected: ...". Provenance correctly says user-entered. The plug-in hybrid
withholding stays on (conservative), but choosing "enter its figures" manually removes the variant,
so it then relies on the backend warning only (Q-81).

### R1-10 Low: choosing a vehicle can reinterpret a typed price
A variant with another energy type calls `withEnergyType`, which keeps a typed price amount but
resets its unit (litre to kWh and back). Code reading.

### R1-11 Low: documentation and plan drift
UI-preview plan §2 forbids client rounding and positions; `format/approx.ts` does both. It is
presentation only (imported only by `RouteFacts`; the request carries the exact distance string),
but the plan should record the exception.

### R1-12 Low: map controls are not localised
MapLibre's zoom, gesture and marker texts are not passed through the app's messages (code reading).

### R1-13 Info: smaller points
- Elevation totals sum 300 m samples; the "Climb" chip does not say it is approximate.
- `_SNAPSHOT_RETRIEVED_AT` is hard-coded in `snapshots.py`; a same-day rebuild would get the old
  time. Put `retrieved_at` in `markets.json`.
- Non-euro EU prices are in EUR as published; the exchange basis is unverified (documented).
- A query of three spaces passes validation and is forwarded to the provider.

## Verified, no defect found

- **Logs:** with root DEBUG, for timeout, connect and protocol errors, OSError, an unexpected
  exception (500), redirect, 429, 500, content-encoding, oversized and malformed responses, neither
  the query nor the coordinates appeared in log records, stdout/stderr or the response. No retry or
  redirect following. `python -m carpool_eval` disables the access log. Starting uvicorn another way
  would not (lookup GETs carry no places).
- **Config:** unsafe provider URLs stop startup. URLs come only from the environment; paths are fixed.
- **Limits:** size caps and total timeouts exist; an oversized trace omits only the road mix.
- **Validation:** live 422s for a missing parent, unknown parameter, lowercase country, short query.
- **Provenance:** by code reading, edits of distance, consumption and price drop `provider`;
  journey, country, energy-type and variant changes clear untouched looked-up values. `useLookup`
  aborts and keys answers, and a result is marked outdated if inputs changed while it was in flight.
- **Snapshots:** a rebuild from the downloaded files (checksums match the doc) is byte-identical for
  all four outputs. Spot checks match: Corolla 2027/2026 `comb08` 33/34 as `mpg_us`; 208 upper value;
  EU cells per 1000 L (DE, PL, CZ, HU, SE) against per-litre output. All EPA plug-in records are
  flagged by `atvType`; no French rating below 3 L/100 km is offered. EPA values are US mpg per the
  source definition. The Tunisian and EIA values were reproduced by the script, not read by hand.
- **CSP:** the existing `frontend/dist` served with the ADR-0010 policy drew a map canvas with no
  `securitypolicyviolation` events and no fallback.
- **Repeated page top in `mobile-result.png`:** not duplicated DOM. A similar full-page capture
  shows the same repeat while the live DOM has one `.search`, `h1`, `header`, `form`, `.routes` and
  `.results`. It is a capture artefact; its exact cause was not established.
- **Route honesty:** the avoid route is labelled "where possible"; road mix is stated not to change
  the estimate.

## Checks actually run

- `pytest tests/verification/test_lookups_route_first_review.py`: 35 passed. ruff and mypy clean.
- `vitest run .../reviewRouteFirstState.test.tsx`: 1 passed, 1 expected failure (R1-01).
- Chrome through playwright-core, with place search and routes mocked; vehicles, prices and
  evaluation from the local backend; real OpenFreeMap tiles.
- No Photon or Valhalla request was made by this review.

## Limitations

Full backend and frontend suites, `npm audit` and `pip-audit` were not run here. No screen-reader,
real-device, RTL or real-provider testing. The upstream sources were not re-downloaded.
