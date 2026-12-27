# M1 Quality Review — Black-Box Differential and Adversarial Review (Agent 5, wave 2)

Date: 2026-12-04. Branch: `m1/core` (working tree on top of 7f17557).
Scope: the M1 backend as served over HTTP, an independent cross-check of the ISO 4217 table, and an
adversarial reading of `backend/src/carpool_eval`. The finding numbers continue from
`M0-quality-review.md` (the last number there is Q-50; Q-51 to Q-54 were wave-1 questions that the
coordinator has decided).

## 1. Summary

- The calculation engine agrees **exactly** with the independent `Fraction` oracle on every generated
  and fixture case through the HTTP API. This covers the full 200 bodies and the `{pointer, code}`
  sets of 422 bodies. No calculation, rounding, presentation or explanation difference was found.
- New findings: **Critical 0, High 0, Medium 2** (Q-55, Q-56), **Low 3** (Q-57 – Q-59),
  **Info 2** (Q-60, Q-61). There are also two Info notes on the oracle and spec alignment (§5).
- Each Medium or Low defect that is reachable through the API has a strict-xfail test. A test turns
  into an XPASS failure when the defect is fixed, and must then be un-marked.

## 2. Findings

| ID | Severity | Area | Finding | Evidence | Recommendation |
|---|---|---|---|---|---|
| Q-55 | Medium | security / middleware | Unhandled exceptions produce a 500 **without** the security headers (`x-content-type-options`, `cache-control: no-store`, CSP and the others) and without `x-request-id`. Starlette's `ServerErrorMiddleware` wraps the user middleware stack. Its response is therefore built outside `SecurityMiddleware`. ADR-0007 requires the headers on all responses. The existing 500 test checks the problem body only, not the headers. | `test_api_adversarial.py::test_internal_error_response_carries_security_headers` (xfail strict). The clock raises, giving status 500 with the security headers absent. Confirmed with `--runxfail`: the test fails on the missing header assertion. | Make the last-resort handler part of the security layer. For example, catch `Exception` inside `SecurityMiddleware` (or in an outermost pure-ASGI wrapper), then emit the problem body and the headers there. Extend the Agent 3 500 test to assert the headers and `x-request-id`. |
| Q-56 | Medium | robustness / validation | A syntactically valid JSON integer with more than 4300 digits (for example in `occupancy.occupant_count` or `trip.distance.value` position) returns **500**. `json.loads` raises `ValueError` from Python's integer-string conversion limit. `routes.parse_json_object` catches only `JSONDecodeError`. The body is under 64 KiB, so any client can trigger the 500 cheaply. Combined with Q-55, the 500 also lacks the security headers. | `test_api_adversarial.py::test_huge_json_integer_is_a_validation_error_not_500[occupant_count / distance]` (xfail strict). Observed status 500. | Catch `ValueError` in `parse_json_object` and map it to 400 `malformed_request`, or 422 `invalid_type` at the pointer. Alternatively, pass a `parse_int` hook that rejects tokens above a sane length. Either fix is local to `routes.py`. Document the chosen status in the API contract. |
| Q-57 | Low | validation / spec conformance | `retrieved_at` values whose offset minutes are 60 or more (`+05:60`, `-01:99`) are accepted with 200. RFC 3339 `time-numoffset` limits minutes to 00–59, as decided in Q-52. The server uses `datetime.fromisoformat`, which is lenient here. The leap-second (`:60`) and space-separator cases decided in Q-52 **are** rejected correctly. | `test_api_adversarial.py::test_retrieved_at_offset_minutes_above_59_are_invalid[+05:60, -01:99]` (xfail strict). Observed status 200. The oracle (`is_rfc3339_date_time`) rejects them. | Validate the offset with the same anchored pattern the contract states, or check `utcoffset()` components after parsing. Add both values to Agent 3's validation tests. |
| Q-58 | Low | data / spec | **XAD** (Arab Accounting Dinar) is accepted as a currency with 2 minor units. It is an ISO 4217 *fund* (IsFund) unit of account, like XDR, XSU and XUA, which spec §5.5 already excludes. Nothing breaks: the arithmetic is correct and no fixture uses XAD. However, a user can price a carpool in a unit nobody pays with, which is inconsistent with the exclusion rationale. | `test_currency_table.py::test_xad_fund_unit_is_currently_supported` pins the current state. The edge case "XAD accepted as estimate currency (Q-58)" in `test_api_adversarial.py` returns 200. | **Product-owner/spec decision (Agent 1).** Recommended: add XAD to the §5.5 exclusions. Better still, define the exclusion **by rule** ("IsFund rows, rows with minor units N.A., and the precious-metal and testing codes") rather than by an enumerated list, so that future List One changes cannot reopen the gap. Update the pinning test together with the decision. |
| Q-59 | Low | robustness / error semantics | An object key containing a lone surrogate (`"\ud800"`) is reported as 422 `invalid_type` at pointer `""` (the root). The body is conforming, but the error is misattributed: the request is not a validation failure of the root type, it is not representable text. | `test_api_adversarial.py::test_lone_surrogate_key_does_not_crash` (passing; the test accepts 400 or 422 and asserts conformance). Observed: 422 `invalid_type` at `""`. | Prefer 400 `malformed_request` for strings or keys that cannot be encoded as UTF-8. Not urgent. |
| Q-60 | Info | privacy / logging | The request log never contains submitted **values**; this was verified. It does contain unknown field **names** inside error pointers. Those names are client-chosen text, so a client can place arbitrary short strings, potentially personal data, in the logs. | `test_api_adversarial.py::test_request_log_never_contains_submitted_values` and `::test_request_log_records_unknown_field_names` (both pass; the second pins the behaviour). | Acceptable for M1. Optionally log only the error **codes**, or truncate or hash unknown key names. Record the choice in the privacy notes. If the log format changes, update the pinning test. |
| Q-61 | Info | robustness | With a clock at 9999-12-31, `/v1/evaluations` returns 500 because `date + 1 day` overflows. This is unreachable with a real clock. | `test_api_adversarial.py::test_evaluation_on_the_last_representable_day_does_not_crash` (xfail strict). Observed status 500. | No action needed for M1. If fixed, guard the computation or document the supported clock range. |

## 3. XAD view (task 2)

The independent derivation from `backend/data/iso4217.csv` matches `docs/data/currency-source.md`:

- 178 distinct codes;
- every §5.5 exclusion exists in the source, so there is no typo that would silently exclude nothing;
- every row without numeric minor units is excluded;
- 156 supported codes, with minor units {0: 16, 2: 133, 3: 7};
- `FIXTURE_MINOR_UNITS` and the R01 `expected_currencies_subset` agree with the table.

The `/v1/reference` currency list equals this derivation as a set.

The only discrepancy is the treatment of XAD (Q-58). It is a fund unit of account that has numeric
minor units, so the list-based exclusion misses it. This is a scope and semantics decision, not an
implementation bug.

## 4. What was verified and how

All commands were run from `backend/` with `uv run`. Generated runs use `HYPOTHESIS_PROFILE=ci`
(`derandomize=True`, defined in `tests/conftest.py`), so the examples are a fixed function of each
test.

### 4.1 Differential tests (`tests/verification/test_differential_api.py`)

The app is built only through the composition seam:
`create_app(settings=load_settings({"CARPOOL_ENV": "test"}), clock=fixed_clock(evaluated_at))`.
It is driven with `TestClient(raise_server_exceptions=False)`. The oracle receives the same ISO table,
derived independently from the raw CSV (`fixture_data.supported_minor_units`).

| Test | Cases (CI profile) | Assertion |
|---|---|---|
| All normative fixtures | every fixture | 200: the body equals the oracle **and** the fixture. 422: the `{pointer, code}` set equals the fixture. |
| `evaluation_cases()` | 300 | The full body equals the oracle exactly; `assert_conforms_evaluation_result`. |
| `invalid_cases(code)` | 12 codes × 75 | The oracle's error set equals the strategy's expectation, which equals the API's set; `assert_conforms_problem(422)`. |
| `invalid_cases()` (any code) | 150 | Same as above. |
| `multi_error_cases()` | 150 | Same as above; every field error is reported. |
| `phase3_suppressed_cases()` | 150 | Same as above; cross-field checks are skipped after field errors (Q-51 and Q-54 semantics). |
| `/v1/reference` | 1 | Non-currency keys equal the oracle; the currency set equals the table; R01 subset and exclusions hold; conformance. |
| `/health` | 1 | `{"status": "ok"}`. |

Result: no difference between the API and the oracle in any case.

### 4.2 Adversarial tests (`tests/verification/test_api_adversarial.py`)

The following cases are run through the API against the oracle. They are 19 hand-built edge cases:

- XAD as the estimate currency;
- non-UTC clocks;
- leap second and space separator in `retrieved_at` (Q-52);
- 64- and 65-character `provider_id`;
- an invalid `kind` combined with a non-string `provider_id`;
- the `-0` token;
- unknown keys containing `/`, `~` and non-ASCII characters;
- and others.

Transport and robustness checks:

- a `1e400` token gives 422 `invalid_type`;
- deep nesting gives 400;
- a chunked oversize body gives 413 with the security headers;
- 415, 400, 404 and 405 bodies conform to the problem schema;
- log-content checks (Q-60).

The four strict xfails (Q-55, Q-56, Q-57, Q-61) were each run with `--runxfail` and confirmed to fail
for the stated reason, not incidentally.

### 4.3 Source review (`backend/src/carpool_eval`)

Files read:

- `main.py`, `config.py`;
- `api/routes.py`, `api/middleware.py`, `api/models.py`, `api/validation.py`, `api/responses.py`;
- `application/evaluate_offer.py`;
- `domain/numbers.py`, `domain/presentation.py`, `domain/estimate.py`, `domain/explanations.py`,
  `domain/currency_table.py`, `domain/money.py`, and the formatting part of `domain/evaluation.py`.

Observations without findings:

- No `float` or `math` calls in calculation paths. The only float is request latency in the log.
- Rounding (half away from zero) and the presented-range step `max(10^(e−1), 10^−minor)` match the
  spec. This was confirmed differentially.
- CORS headers are stripped deliberately in `middleware.py`.
- Credentials and values are not logged.
- `format_evaluated_at` uses `strftime("%Y…")`. For years below 1000 the output is
  platform-dependent. This is unreachable with a real clock and is not filed.

### 4.4 Static checks and suite results (actual outputs are in the Agent 5 wave-2 handoff)

- `uv run ruff format --check tests/verification tests/contract`
- `uv run ruff check`
- `uv run mypy` (strict, tests included)
- `HYPOTHESIS_PROFILE=ci uv run pytest tests/verification tests/contract -q`
- `HYPOTHESIS_PROFILE=ci uv run pytest -q`

## 5. Oracle and spec alignment notes (Info)

1. **Q-52 applied.** The oracle's `is_rfc3339_date_time` now requires:
   - seconds 00–59;
   - hours ≤ 23 and minutes ≤ 59;
   - offset hours ≤ 23 and offset minutes ≤ 59;
   - a valid calendar date;
   - T/t and Z/z accepted in either case.

   The strategies generate valid variants: case variants, offsets 0, +01:00, −05:00, +05:30 and
   ±23:59, and fractions with 0 to 9 digits. They also generate invalid ones: leap second, space
   separator, empty fraction and `+0100`.
2. **Provider-field type checks are independent of `kind`.** The server reports phase-1
   `invalid_type` on `provider_id` and `retrieved_at` even when `kind` itself is invalid. The oracle
   was aligned to this behaviour, which is reasonable. The spec could state it explicitly so that a
   future refactor does not change it silently.

## 6. Limitations

- The differential tests use one fixed seed (CI profile). Any disagreement found by the larger
  dev-profile runs is not covered by this report. In the last dev-profile run of
  `test_differential_api.py` and `test_strategies.py`, all 97 tests passed.
- Agreement between the oracle and the API shows that two implementations of the **same spec**
  agree. It does not show that the spec's estimates are accurate for real trips.
- The security review covers the application layer only: no deployment, TLS or proxy configuration
  exists yet.

## 7. Resolution status (added by Agent 1, 2026-12-04)

These are Agent 1's notes; the findings above are unchanged. All fixes are in commit `b250c0a`.

| ID | Status | Resolution |
|---|---|---|
| Q-55 | Fixed | `SecurityMiddleware` catches unhandled exceptions and sends the 500 problem body itself, so the security headers and `x-request-id` apply. It logs the exception type and frames, never the message. Starlette's handler no longer builds the response. The Agent 3 500 test now asserts the headers and runs with server exceptions re-raised. |
| Q-56 | Fixed | A `parse_int` hook maps integer tokens longer than 20 digits to ±10^20. The client gets the field's ordinary 422 code (`value_out_of_range` for `occupant_count`, `invalid_type` where a decimal string is expected). Recorded in spec §5.4. |
| Q-57 | Fixed | The `retrieved_at` pattern limits offset hours to 00–23 and minutes to 00–59. Recorded in spec §5.4. |
| Q-58 | Open: product-owner decision | XAD handling (risk R-15). |
| Q-59 | Fixed | A key with a lone surrogate is 400 `malformed_request`. Agent 5's test, which accepts 400 or 422, still passes. Agent 3 tests assert 400. |
| Q-60 | Noted | Info only, no change. |
| Q-61 | Fixed | The future-date check compares the day difference, so no date after the evaluation date is computed. |

The strict xfail markers for Q-55, Q-56, Q-57 and Q-61 were replaced by resolution comments, after a full run showed all six cases as strict XPASS. With the markers removed, the full suite gives 752 passed, 0 xfailed (Hypothesis `ci` profile). Domain branch coverage is 100%.

## 8. Re-review (Agent 5, wave 3)

Date: 2026-12-04. Scope: the fixes in `b250c0a` (backend, Q-55 – Q-61) and `61433af` (frontend,
Q-88 – Q-93), each attacked rather than re-read. New tests are in
`backend/tests/verification/test_api_adversarial_wave3.py` (seam-only imports, added to the
black-box list in `test_oracle_units.py`). Every new strict xfail was run with `--runxfail` and
fails for the stated reason.

### 8.1 Verdicts

| ID | Verdict | Evidence (wave 3) |
|---|---|---|
| Q-55 | **Fixed**, with residuals Q-96, Q-97, Q-99 | 500 from a failing clock: security headers and `x-request-id` present; the exception message appears in neither the response nor **any** log record (all loggers, DEBUG); one `unhandled_exception` line with the type and the matching request id. A streaming response failing after its first chunk (probe route through the full stack): exactly one `http.response.start`, no problem body appended, message not logged. `CancelledError` and `KeyboardInterrupt` propagate and no response is started (the handler catches `Exception` only). Logged frames are code locations (`file:line:function`), no values. |
| Q-56 | **Fixed** | `occupant_count` tokens of 19 digits (> 2^63), 2^63, 2^64, 20 nines, 21 digits, 4301 digits, both signs, `-0`, `-1`, `0` all give 422 `value_out_of_range`; `2.0`, `-0.0`, `3e0`, `±1e400` and a 5000-digit fraction give `invalid_type`. 21-digit, 5000-digit, `-0` and `0` tokens in all four decimal-string fields give `invalid_type`. In `additional_expenses`: a huge scalar gives `invalid_type`, three huge items give three item errors, eleven give `too_many_items` only. Huge integers inside an unknown member give `unknown_field`; a top-level huge integer gives 400. |
| Q-57 | **Fixed** | `+24:00`, `-24:00`, `+23:60`, `+99:99`, `+2:00`, `+0200`, `+02`, `T24:00:00`, year `0000` give 422; `-00:00`, `±23:59` and a 2000-digit fraction are accepted. All agree with the oracle. Instants whose UTC value falls outside years 1–9999 (`9999-12-31T23:59:59-23:59`, `0001-01-01T00:00:00+23:59`) give 200 without a crash, because `retrieved_at` is never converted to UTC. |
| Q-58 | Open: product-owner decision | Unchanged (R-15). |
| Q-59 | **Fixed for keys**; values: see Q-98 | A valid surrogate pair in a key is an ordinary `unknown_field` (`/😀`). A reversed pair, a lone-surrogate key nested in a known object and one inside an array item all give 400; raw UTF-8-encoded surrogate bytes give 400. A lone surrogate in a currency, decimal or date value gives the oracle's field error, with no 500. |
| Q-60 | Noted | Unchanged; still pinned by the wave-2 test. |
| Q-60 | Resolved (2026-12-09) | Unknown field names are now logged as `?` (decision SEC-02 in [M4a-security-privacy-review.md](M4a-security-privacy-review.md)); the pinning test became `test_request_log_masks_unknown_field_names`. |
| Q-61 | **Fixed** | Clock and `observed_on` combinations at 0001-01-01 and 9999-12-31 (including the staleness boundary 31/32 days after 0001-01-01, and 9999-12-30/31 against a 9999-12-31 clock) all give the oracle's result. The **oracle** had the same overflow (`evaluation_date + 1 day`); it now compares a day difference (`oracle.py`, my file). |
| Q-88 | **Partially fixed**: items 2–6 done; item 1 (type-aware rule) not done | Destructuring, `JSON.parse`, `globalThis.*`, libraries and bitwise forms are now caught. New bypasses: Q-100. |
| Q-89 | **Fixed** | `src/i18n/catalogues.test.ts` present and passing inside `npm run check`. Not adversarially probed beyond that. |
| Q-90 | **Fixed for direct forms**; wrapped forms bypass (Q-100) | `a.amount > b.amount` and `(a.amount) > (b.amount)` are flagged. |
| Q-91 | **Fixed** | With `VITE_API_MODE=mock`, `vite build` fails for modes mock, staging, production, development and test; `--mode mock` without the variable fails; `Mock` and an empty value fail as invalid. A real minified bundle with a direct static import of the mock module (temporary entry, deleted) is caught by `check-dist.mjs` (6 markers, exit 1). |
| Q-92 | **Fixed** | `problem.ts` reviewed: unknown problem and field-error codes become `unrecognized`; `received_code` is kept only when it matches `^[a-z][a-z0-9_]{0,63}$`. |
| Q-93 | **Fixed** (no CI exists yet) | `npm run check` runs typecheck, lint, tests, the `gen:api` drift check, build and `check-dist`. A temporary `.js` probe in `src/` was linted by the arithmetic rules. |

### 8.2 New findings

| ID | Severity | Area | Finding | Evidence | Recommendation |
|---|---|---|---|---|---|
| Q-96 | Low | observability | A client that disconnects before sending its body makes Starlette raise `ClientDisconnect` from `request.body()`. `SecurityMiddleware` logs it as an ERROR `unhandled_exception` with full frames, and the request line records status 500. Any client can produce error-level alarms and inflate the 500 rate at will. | `test_client_disconnect_is_not_logged_as_unhandled_server_error` (xfail strict). | Treat `ClientDisconnect` (or an `http.disconnect` message) as a client event: no problem response, no ERROR line, a distinct request-log outcome. |
| Q-97 | Info | security / middleware | An exception raised by `receive()` while `SecurityMiddleware` reads the body is outside the new `try`. It reaches Starlette's `ServerErrorMiddleware`: a plain-text 500 **without** the security headers, and the exception propagates to the server, which logs its traceback **with the message**. Not reachable with uvicorn, whose `receive` does not raise. | `test_exception_while_reading_body_is_still_handled_by_the_security_layer` (xfail strict). | Move `_read_limited_body` inside the same last-resort `try`. |
| Q-98 | Low | validation / error semantics | A lone surrogate in an **enum** value (`unit`, `kind`, `energy_type`, `consumption_basis`, `per_unit`, `cost_sharing_method`, …) gives 422 `invalid_type`. Pydantic raises `string_unicode` for `Literal` fields, which falls through to the type-mismatch mapping. The token is a JSON string, so `invalid_type` is wrong; non-enum string fields are unaffected. | `test_lone_surrogate_in_an_enum_value_is_not_a_type_error` (7 locations, xfail strict). | Agent 1 decides: 400 `malformed_request` for any string that is not valid Unicode (consistent with Q-59; simplest at parse time), or `unsupported_value` as the oracle says. Record the choice in spec §5.4. |
| Q-99 | Info | observability | The request log line does not record that an exception happened. After a failure in mid-response it reports the started status (200). After a cancellation where nothing was sent it reports 500. `state["exception"]` is set but `_log` never writes it. | Mid-response and cancellation tests in the wave-3 file (behaviour observed, not asserted). | Add `exception` (type name) to the request record when set. |
| Q-100 | Low | frontend / no-client-arithmetic | With **no** disable comments, `npm run lint` passes all of the following (temporary probe, deleted): API fields wrapped in TS or logical nodes, as in `(a.value ?? '') > (b.value ?? '')`, `(a.value as string) < (b.value as string)`, `(x as string) + (y as string)`, `satisfies` forms and `(o?.['amount'] ?? '') + 'x'`; `n++` / `--n` (numeric coercion); `new Float64Array([v])[0]`; `const g = globalThis; g.Math.round(…)`; and direct `eval('1.5*2')`, which no rule flags at all. Only the first group is a realistic accidental pattern; none of these is in the README checklist. | Probe run against `61433af`; only the control line was flagged. | Let the operand selectors look through `TSAsExpression`, `TSSatisfiesExpression`, `TSNonNullExpression` and `LogicalExpression[operator='??']`; enable `no-eval` and `no-plusplus` (`allowForLoopAfterthoughts`); add the cases to `no-client-arithmetic.test.ts` and the README checklist. The type-aware rule from Q-88 (1) would cover most of this. |

New totals: **Critical 0, High 0, Medium 0, Low 3** (Q-96, Q-98, Q-100), **Info 2** (Q-97, Q-99).

### 8.3 Gates run (wave 3)

From `backend/`: `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy` and
`uv run lint-imports` all pass (3 contracts kept). `HYPOTHESIS_PROFILE=ci uv run pytest -q -p
no:cacheprovider` gives 834 passed, 9 xfailed (the Q-96, Q-97 and Q-98 markers).

From `frontend/`: `npm run check` exits 0 (10 test files, 182 tests; drift check OK; build OK;
`check-dist OK`).

## 9. Wave-3 resolution status (added by Agent 1, 2026-12-04)

| ID | Status | Resolution |
|---|---|---|
| Q-96 | Fixed | If the buffered body ends in `http.disconnect`, the app is not called. The request line is logged at INFO with `"status": null, "outcome": "client_disconnected"`. |
| Q-97 | Fixed | The body read is inside `SecurityMiddleware`'s last-resort handler. |
| Q-98 | Fixed (decision) | A lone surrogate in an enum value is `unsupported_value`, as the oracle says. Pydantic's `string_unicode` error is raised only for Literal fields. The blanket 400 alternative was tried and rejected: it broke the wave-3 test that pins non-enum values as ordinary field errors. Recorded in spec §5.4. |
| Q-99 | Fixed | The request line has an `outcome` of `exception`, `client_disconnected` or `aborted` (cancellation or shutdown, which is re-raised). `status` is null when no response was started. |
| Q-100 | Fixed (residual in M3) | Agent 2 added two local ESLint rules and turned on the eval, plus-plus and typed-array bans. Each reported bypass has a RuleTester case. A type-aware rule (Q-88 item 1) remains a "Known M3 item" in `frontend/README.md`. |

The nine wave-3 strict xfails showed as strict XPASS and were replaced by resolution comments. Agent 1 then ran the backend gates: ruff, format, mypy, lint-imports, and `HYPOTHESIS_PROFILE=ci` coverage run, giving **846 passed, 0 xfailed**, with domain branch coverage at 100%. Frontend `npm run check`: 231 tests passed, exit 0.

## 10. Re-review (Agent 5, wave 4)

Date: 2026-12-04. Scope:
- `66be568` (backend, Q-96 – Q-99);
- `129f9c2` (frontend, Q-100);
- Agent 1's **uncommitted** `middleware.py` restructure for Q-101 (the working tree at the time of this review).

New tests are in `backend/tests/verification/test_api_adversarial_wave4.py`. They import only the seam, are on the black-box list, and drive the composed ASGI app with scripted `receive`/`send` calls.

### 10.1 Verdicts

| ID | Verdict | Evidence (wave 4) |
|---|---|---|
| Q-96 | **Fixed** | A disconnect after 0, 1 or 3 body chunks gives no response and no ERROR record. It is logged with `status: null` and `outcome: client_disconnected`, and no part of the partial body appears in any log. A disconnect on `GET /health`, `/v1/reference` or an unknown path behaves the same way. A complete body followed by a disconnect is still answered (200, no outcome). An oversize chunk followed by a disconnect is still 413. |
| Q-97 | **Fixed** | `receive()` failing after a first chunk gives a 500 with the CSP, cache-control and `x-request-id` headers and `outcome: exception`; the message is not logged. |
| Q-98 | **Fixed** (decision: `unsupported_value`) | The wave-3 tests pass at all 7 enum locations. A lone-surrogate string where an int, object or array is expected stays `invalid_type`. |
| Q-99 | **Fixed** | `CancelledError`, `KeyboardInterrupt` and `SystemExit` during the body read are re-raised. Nothing is started, the request line reads `status: null, outcome: aborted`, and no `unhandled_exception` is logged. A failed send of a normal 200 body is swallowed: the request line reads `status: 200, outcome: exception`, with no second start. |
| Q-100 | **Fixed for every reported bypass** (residuals Q-102, Q-103) | All 10 wave-3 bypasses are now flagged: the wrappers (`??`, `as`, `satisfies`, optional computed), `++`, typed arrays, `eval`, and global aliasing at the aliasing line. Of the fresh variants, these are flagged: conditional, sequence, `DataView`, `BigInt64Array`, `Atomics`, indirect eval, `Function()`, and `const { Math } = globalThis`. Probe files deleted. |
| Q-101 | **Fixed in the working tree** (Agent 1, uncommitted) | Before the change, a transport error while sending the 500 escaped with the original exception, and its message, as `__context__`. After it, no secret appears in the escaping chain or the logs for start or body failures; the outcome stays `exception`; there is at most one start. The 413 path keeps its headers, a single start and `payload_too_large`. A failed 413 send escapes with no chain. The strict xfail was replaced by a resolution comment after it XPASSed. |

### 10.2 Values never logged

No log record from any logger contains a planted secret on any of these paths:
- 422 with secret values;
- 400 malformed;
- 415 with a secret content type;
- 413;
- 404 with a secret in the path, the query string, `Authorization` and `Cookie`;
- 200 with a secret in the query string, `X-Forwarded-For` and `User-Agent`;
- a disconnect with a secret partial body.

Unknown key **names** are still logged; this is Q-60 and remains pinned.

### 10.3 New findings

| ID | Severity | Area | Finding | Evidence | Recommendation |
|---|---|---|---|---|---|
| Q-101 | Info | privacy / middleware | Sending the 500 inside the `except` block let a transport failure carry the original exception (`__context__`) to the server. The server's traceback log would print the original message. It is not reachable with uvicorn, which ignores sends after a disconnect. | `test_failed_send_of_the_500_does_not_carry_the_original_exception` (was a strict xfail). | **Fixed** in the working tree; commit it with the tests. |
| Q-102 | Low | frontend / no-client-arithmetic | `API_VALUE_FIELDS` is hand-written and misses contract number fields. Examples: `max_distance_km`, `max_energy_price`, `max_expense_amount`, `max_advertised_price`, `typical_min`/`typical_max`, `hard_min`/`hard_max`, `additional_expenses_total`, `input_amount`/`input_value`, `consumption`, `minor_units`, `occupant_count_min`/`_max` and `stale_price_threshold_days`. `ref.max_distance_km < userInput` passes lint, and a client-side limit check duplicating the backend's L-rules is a realistic M3 pattern. | Probe F01–F04: none flagged. | Derive the list from `src/api/generated/schema.ts`, every `DecimalString`/`SignedDecimalString`/`Money` and numeric field, or add a test that fails when a schema number field is missing from it. |
| Q-103 | Info | frontend / no-client-arithmetic | Residuals not in the README checklist: `await import('decimal.js')` (`no-restricted-imports` does not cover dynamic imports; it needs a new dependency, which review catches); call or index wrappers around optional fields (`String(a.value) > String(b.value)`, `[a.value][0]`); and the default `.sort()` on decimal strings. | Probe F08, F11, F20 and G01: not flagged. | Add these to the checklist. Use `no-restricted-syntax` on `ImportExpression[source.value=/…/]` for the library list. |
| Q-104 | Info | observability | A transport failure while sending the 413 logs `status: 413` with `outcome: aborted`. The status is the attempted one, and "aborted" also stands for cancellation. | `test_failed_send_of_the_413_escapes_without_a_chain`. | Optional: use a distinct `send_failed` outcome. |

New totals (wave 4): **Critical 0, High 0, Medium 0, Low 1** (Q-102), **Info 3** (Q-101, which is fixed, Q-103 and Q-104).

### 10.4 Open Critical or High findings across all M1 reviews (exit criterion 4)

- **Code, security and reliability:** none open. M0 Q-01 (Critical) and Q-02/Q-03 (High) were fixed and re-verified in M0. The M1 quality and frontend reviews raised no Critical or High finding.
- **Product semantics:** **two High findings are open**, Q-80 and Q-81 in `M1-evidence-assessment.md` (plug-in hybrid ratings: a wrong-direction `above_range` label, and no warning for Euro 6e-bis ratings). They are held for a product-owner decision by instruction. Criterion 4 is therefore met for code findings only, **not** unconditionally.

### 10.5 Gates run (wave 4, with Agent 1's uncommitted `middleware.py`)

From `backend/`:
- `uv run ruff check .`: All checks passed.
- `uv run ruff format --check .`: 66 files already formatted.
- `uv run mypy`: no issues in 65 source files.
- `uv run lint-imports`: 3 kept, 0 broken.
- `HYPOTHESIS_PROFILE=ci uv run pytest -q -p no:cacheprovider`: **876 passed**, 0 xfailed.

From `frontend/`: `npm run check` exits 0 (11 test files, 231 tests; gen:api check OK; build OK; check-dist OK).
