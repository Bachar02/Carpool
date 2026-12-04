# M1 Exit Report — Core Domain and Calculator

Author: Agent 1 (technical lead). Date: 2026-12-04. Branch: `m1/core`. Nothing has been pushed.

## 1. Outcome

M1 meets its implementation exit criteria (plan §9). **One governance condition needs a product-owner decision.** Two High findings from the evidence assessment, Q-80 and Q-81 (plug-in hybrid labelling), are still open. Your M1 instruction said to keep the approved rules unchanged and bring these decisions back before M3, so they were deliberately not fixed. Plan §9 criterion 4, however, requires no open High findings. Please confirm that M1 closes with Q-80 and Q-81 carried to the pre-M3 decision (§6).

## 2. What exists

- **Calculation engine** (`backend/src/carpool_eval/domain/`), methodology v1.0.0:
  - exact `Fraction` arithmetic, no floats (enforced by an AST test);
  - unit and currency handling;
  - consumption bands;
  - cost sharing over 2–8 occupants;
  - presentation rounding;
  - comparison;
  - confidence;
  - explanation codes;
  - §5.4 validation codes.
- **API:**
  - `POST /v1/evaluations`, `GET /v1/reference`, `GET /health`, conforming to `contracts/openapi.yaml` v1.0.0;
  - strict Pydantic validation with the spec's three-phase precedence;
  - RFC 9457 problem responses;
  - streaming 16 KiB body limit;
  - security headers on every response, including 500s;
  - server-generated request ids;
  - a privacy-preserving request log (no bodies, values, query strings or IPs);
  - no CORS, no docs endpoints.
- **Provider ports** (`ports/providers.py`): typed interfaces only. No provider is integrated and nothing costs money.
- **Currency data:** ISO 4217 List One (SIX, published 2026-09-17), with provenance in `docs/data/currency-source.md`.
- **Frontend scaffold** (`frontend/`):
  - Vite, React and TypeScript, with types generated from the contract and a drift check;
  - a mock API built from the fixtures, which a build can never include;
  - lint rules that stop client-side arithmetic on API values;
  - an ICU catalogue policy;
  - a single `npm run check` gate.

  The evaluation UI itself is M3.

## 3. Exit criteria (plan §9)

| # | Criterion | Result |
|---|---|---|
| 1 | All fixtures pass, and the independent oracle agrees | All 54 evaluation fixtures and R01 reproduce exactly through the API, with both the mock and the real ISO table. Agent 5's independent oracle agrees with the API on every fixture and on property-generated inputs: there are no calculation differences. |
| 2 | All gates pass, as actually run | §4. |
| 3 | OpenAPI validated and responses conform | `openapi-spec-validator`: OK. The contract conformance tests pass. |
| 4 | No open Critical or High finding in Agent 5's M1 reviews | **Code and security findings: none open** (§5). **Product-semantics findings: High Q-80 and Q-81 are open by product-owner instruction** (§1, §6). |
| 5 | README verified on a clean checkout; docs synchronized | A fresh clone into a scratch directory followed the README: `uv sync`, all backend gates, `npm ci`, `npm run check`, the secret scan and the OpenAPI validation all passed. Spec §5.4, ADRs 0008–0009, the risk register and the reviews are updated. |
| 6 | Handoffs from every agent; local commits under the owner's identity; no push | §7 and §8. Every commit is authored by the configured owner identity and carries no AI trailers. Nothing has been pushed. |

## 4. Verification actually run (final state)

- **Backend** (from `backend/`):
  - `ruff check` and `ruff format --check` clean;
  - `mypy --strict` over src and tests: no issues;
  - `lint-imports`: 3 contracts kept;
  - `HYPOTHESIS_PROFILE=ci coverage run -m pytest`: **876 passed, 0 xfailed**;
  - domain branch coverage **100 %** (858 statements, 132 branches);
  - `pip-audit`: no known vulnerabilities.
- **Frontend** (from `frontend/`):
  - `npm run check` exit 0: typecheck, lint with 0 warnings, **231 tests passed**, gen:api drift check OK, build OK, check-dist OK;
  - `npm audit --omit=dev`: 0 vulnerabilities.
- **Repository:**
  - `detect-secrets` 1.5.0: no findings in tracked files (the only hits were in git-ignored caches and build output);
  - `openapi-spec-validator`: OK.
- **Smoke test:** a real uvicorn server behind the Vite dev proxy answered an evaluation end to end.

A passing suite does not prove that real-world trip estimates are accurate. See risk R-03.

## 5. Review findings and their resolution

- **Agent 5 code and security reviews** (`M1-quality-review.md`, `M1-frontend-review.md`).

  Fixed and re-verified by Agent 5:
  - **Q-55** (Medium): 500s lacked the security headers.
  - **Q-56** (Medium): very long integers gave a 500.
  - **Q-57** (Low): the timestamp offset range was not checked.
  - **Q-59** (Low): lone surrogates in keys.
  - **Q-61** (Info): a date overflow on 9999-12-31.
  - **Q-88 to Q-93** (frontend: lint bypasses, mock build, unknown error codes, ICU, lint coverage).

  Fixed afterwards:
  - **Q-96 to Q-99** (Low/Info: disconnect logging, body-read fault, enum surrogate code, abnormal outcomes in the request log).
  - **Q-100** (Low: further lint bypasses).
  - **Q-101** (Info): a failed 500 send could chain the original exception.

  Agent 5's wave-4 re-review: see §5.1.
- **Remaining M3 items** (frontend, Agent 2):
  - **Q-88(1):** a type-aware arithmetic lint rule;
  - **Q-94:** locale coupling;
  - **Q-95:** `<bdi>` isolation;
  - **Q-102** (Low): the lint rule's list of API number fields is written by hand and incomplete. Derive it from `schema.ts`, or add a test that fails when a field is missing;
  - **Q-103** (Info): dynamic `import()`, `String()` and array-index wrappers, and the default `.sort()` on decimal strings, get past the rule.
- **Accepted as is:** **Q-104** (Info). A failed 413 send is logged with `outcome: aborted`. It is not reachable with uvicorn.
- **Agent 5 evidence assessment** (`M1-evidence-assessment.md`):
  - **Q-80 and Q-81 (High), Q-82 and Q-83 (Medium):** plug-in hybrid ratings. No code change, by instruction.
  - **Q-85:** the uncertainty bands are not empirically validated. The +20 % official band equals the *average* real-world gap, not an upper bound.

### 5.1 Agent 5 wave-4 re-review

Recorded in `M1-quality-review.md` §10.

- **Backend:** Agent 5 attacked the fixes for Q-96 to Q-99 and Q-101 and they held:
  - disconnects after 0, 1 or 3 chunks and on GET requests;
  - `receive()` failing mid-body;
  - `CancelledError`, `KeyboardInterrupt` and `SystemExit`;
  - failed sends on 200, 500 and 413 responses;
  - planted secret values in 7 request locations.
- **Frontend:** all 10 bypasses reported for Q-100 are now flagged by lint.
- **New findings:** Q-102 (Low), Q-103 (Info) and Q-104 (Info). None blocks M1.
- **Agent 5's statement on criterion 4:** no Critical finding is open, and no High code, security or reliability finding is open. The only open Highs are Q-80 and Q-81, held for the product owner.

## 6. Product-owner decisions needed

**Before M3:**

1. **Q-45, Q-80 to Q-83 (R-16), plug-in hybrids.** Recommendation:
   - ask "Is it a plug-in hybrid?" and use a charge-sustaining figure, or disclose the limitation (option E);
   - until then, show no comparison label for those cases (option D).
2. **Q-44, the minimum liquid consumption of 0.5 L/100 km.** Recommendation: keep 0.5.
3. **D11 scope.** Recommendation: confirm the current scope.
4. **R-03 and Q-85, uncertainty bands and plausibility limits.** They are approved but not validated against data. Decide whether to keep them as published assumptions, with that limitation shown, or to widen the official band.
5. **R-15 and Q-58, XAD.** Recommendation: exclude it, and define exclusions by rule (units of account, funds, metals, test codes).

**Before any public deployment:**

6. **R-14.** The SIX licence terms for the ISO 4217 list.

**Before M2:**

7. The routing approach and your commercial intent. These affect which provider licences are usable. Research is in `docs/data/provider-research.md`; nothing has been integrated or paid for.

## 7. Agent handoffs (AGENT_TEAM §14 format)

**Agent 1 — Technical lead**
- **Status:** Complete.
- **Implemented:**
  - plan execution and coordination;
  - ADR-0008 and ADR-0009;
  - spec §5.4 clarifications (Q-51, Q-52, Q-54, Q-56, Q-57, Q-59, Q-61, Q-98);
  - risk register;
  - README;
  - this report.
- **Files changed:** `docs/`, `README.md`, `.gitattributes`.
- **Contracts affected:** No. Clarifications only, with no schema change.
- **Verification:** §3 and §4, including the clean-clone run.
- **Limitations:**
  - There is no CI (ADR-0008, R-05), so the gates run locally.
  - One branch with focused commits was used instead of per-area branches.
- **Next dependency:** the product owner (§6, and push approval).

**Agent 2 — Frontend**
- **Status:** Complete for M1 scope.
- **Implemented:**
  - scaffold, generated types and drift check;
  - fixture mock (never in builds);
  - problem parsing tolerant of unknown codes;
  - arithmetic-guard lint rules and a local ESLint plugin;
  - ICU catalogue test;
  - `npm run check`.
- **Files changed:** `frontend/**`.
- **Contracts affected:** No.
- **Verification:** `npm run check` exit 0 with 231 tests; npm audit 0. Independently re-run by Agent 1.
- **Limitations:** the lint guard is name-based, so a type-aware rule is M3 (Q-88(1)). Q-94, Q-95, Q-102 and Q-103 are M3. There is no evaluation UI yet.
- **Next dependency:** the Q-45 decision before M3 result copy; Agent 5 reviews that copy.

**Agent 3 — Backend and domain** (implemented in this session by Agent 1 acting in the Agent 3 role, per the plan's ownership)
- **Status:** Complete.
- **Implemented:** the domain engine, validation, API, middleware, configuration, composition root and port stubs. The fixes for Q-55 to Q-61, Q-96 to Q-99 and Q-101.
- **Files changed:** `backend/src/**`, `backend/tests/{unit,api,contract}`, `backend/pyproject.toml`, `backend/uv.lock`.
- **Contracts affected:** No.
- **Verification:** §4.
- **Limitations:** the bands, limits and D11 rules are approved assumptions, not validated facts (R-03, R-16).
- **Next dependency:** product-owner decisions 1–4 before any change to methodology v1.0.0.

**Agent 4 — Data and integrations**
- **Status:** Complete for M1 scope.
- **Implemented:**
  - the ISO 4217 table with provenance;
  - plug-in hybrid and consumption evidence research;
  - provider research.

  No integrations.
- **Files changed:** `backend/data/iso4217.csv`, `docs/data/**`.
- **Contracts affected:** No.
- **Verification:** the table parses under the strict loader, and Agent 5's currency-table tests pass.
- **Limitations:** the EEA minimum-PHEV query is still to run (the service was unavailable). SIX licence (R-14).
- **Next dependency:** the product owner on R-14 and the routing approach before M2.

**Agent 5 — Quality, reliability and security**
- **Status:** Complete. Four review waves ran; the verdict is in §5.1.
- **Implemented:**
  - an independent oracle;
  - property strategies;
  - a contract conformance harness;
  - differential and adversarial API tests (waves 2–4);
  - frontend and evidence reviews.
- **Files changed:** `backend/tests/verification/**`, `backend/tests/contract/**`, `docs/reviews/M1-*.md` (apart from this report).
- **Contracts affected:** No.
- **Verification:** Agent 5 ran the backend gates (876 passed) and `npm run check` (231 passed), plus the lint probes and fault-injection runs described in §5.1.
- **Limitations:** no tests against a real network or real disconnects. The lint probes are samples.
- **Next dependency:** review the M3 result copy for D11 cases.

## 8. Commits on `m1/core` (oldest first; local only)

See `git log main..m1/core`. All are authored by the product owner's configured identity, with no AI attribution.
