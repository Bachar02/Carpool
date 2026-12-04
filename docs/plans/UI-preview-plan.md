# Plan: first working evaluation UI ("UI preview", early M3)

Author: Agent 1. Date: 2026-12-04. Branch: `ui/evaluation-flow` (from `m1/core`). Status: in progress.

The product owner moved the primary evaluation screen ahead of M2 (instruction of 2026-12-04). This
plan covers that screen only. It uses the existing contract (`contracts/openapi.yaml` v1.0.0) and
methodology v1.0.0 unchanged.

## 1. Problem and expected behaviour

A user opens the app locally, fills in one form and gets, from the real backend:

- the energy used and the estimated energy cost;
- the trip expenses and the suggested contribution per passenger, as presented ranges;
- the contribution for every occupant count from 2 to 8;
- the comparison with an advertised price, where the rules permit a label;
- the confidence level and its factors;
- the assumptions, limitations, warnings, inputs used and calculation steps.

## 2. Binding rules

- **Calculation authority.** Every number shown comes from the API response and is shown through
  `src/format/`. The client computes no amounts, ranges, rounding, positions or unit conversions.
  The lint guard stays on; no new disables of it.
- **Contract.** Requests are built only from fields in the contract and typed with the generated
  types. The server validates. Its 422 pointers are mapped back to the form fields. There is no
  client-side copy of the server's rules, apart from marking empty required fields.
- **Comparison copy** (spec §10.3). The copy is neutral, uses the approved style, and avoids any
  "unfair" wording. An `above_range` display shows the exclusions and the confidence level next to
  it. `difference_from_point` appears only in the breakdown.
- **Plug-in hybrid safeguard (PO, 2026-12-04, Q-80).** When `warnings` contains
  `official_rating_below_typical_range`, the UI shows no position label (below / within / above).
  It shows the advertised price, the estimated range and an explanation instead. This decides
  presentation only; the API and the methodology are unchanged.
  - Q-81, newer plug-in hybrids rated at 2 L/100 km or more, cannot be detected without a new
    field. The `official_rating_may_understate` assumption is shown next to the comparison
    whenever the basis is `official_rating`.
  - The PO decision on Q-45 and Q-80 to Q-83 is still due at the pre-M3 review.
- **Scope.** There are no new fields, codes or business rules, no provider integrations, no
  database and no persistence. Nothing is written to browser storage.
- **Mock data.** The mock stays out of builds; the existing tooling enforces this.

## 3. Ownership

| Agent | Work | Files |
|---|---|---|
| 1 | This plan, spec note for the PO safeguard, integration, end-to-end run, screenshots, report | `docs/**` (except `docs/data`), `README.md` |
| 2 | UI: shell, form, results, states, i18n copy, styles, tests | `frontend/**` |
| 3 | Backend support if integration needs it (none expected) | `backend/**` |
| 4 | Research: free and open data sources (fuel prices, routing licences, the EEA PHEV query). No integration, no spending | `docs/data/**` |
| 5 | Independent review of the UI, its calculation-free boundary, security and behaviour | `docs/reviews/**`, new tests in `frontend/src/**/review*.test.*` only |

## 4. Acceptance criteria

1. `npm run check` passes, with component tests covering:
   - the form building a contract request;
   - the 422 errors being mapped to fields;
   - the loading, network-error and problem states;
   - inputs being kept after a failure;
   - the results rendering from fixtures;
   - each comparison status and position;
   - the plug-in hybrid label being withheld.
2. All backend gates are unchanged and passing.
3. A real uvicorn backend behind the Vite dev server answers a submitted form. This is checked in a
   real browser, with screenshots at desktop and mobile widths.
4. An Agent 5 review leaves no Critical or High finding open.
5. The README explains how to start the app locally.
