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
