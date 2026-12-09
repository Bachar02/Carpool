# M4a security, privacy and reliability review (Agent 5)

Date: 2026-12-09. Branch `m4/trust-and-i18n`, HEAD `d4c2cca` plus the uncommitted working tree
(lookups contract 0.2.0 with the optional `near` bias). Scope: every route registered by
`carpool_eval.main.create_app`, the provider adapters, startup configuration, and the frontend's
exposure of secrets. Providers were always fakes (`tests/api/lookup_support.py`); no real Photon,
Valhalla or tile server was called.

## Verdict

**Acceptable for local development and demos. Not ready for public deployment.**

Privacy holds. I found no path by which typed places, the new `near` coordinate, route coordinates
or vehicle query text reach a log, a problem body or the frontend bundle. There is one exception of
low severity (SEC-02). Input limits, error format, CORS and the API security headers are consistent
on every endpoint. Every provider failure ends in a single attempt and a manual fallback.

The most serious finding is **SEC-01**. The route geometry simplification is super-quadratic and runs
on the event loop. A hostile or faulty routing response therefore freezes the whole server for
minutes. That is Medium today, because the provider has to misbehave first. It should be fixed
before any deployment. SEC-03 (no per-client rate limiting) and SEC-05 (no web-app CSP is served)
are already-known blockers for public deployment (R-07, ADR-0007), and I confirmed both are still open.

## Per-endpoint results

"Problem" means `application/problem+json` with `type/title/status/code`, the security headers, a
server-generated 32-hex `X-Request-Id` and no `Access-Control-*` header (checked by
`assert_problem` in the test module).

| Endpoint | Input limits (verified) | Logs | Errors | Rate limit | Provider / fallback |
|---|---|---|---|---|---|
| `POST /v1/evaluations` | 16 KiB body, declared and chunked (413). JSON only (415 for `text/json`, missing type). Non-UTF-8, non-object, NaN, duplicate keys, lone-surrogate keys, 5 000-digit ints, depth 5 000 all give 400/422, never 500. Unknown fields give 422. | Template, status, pointer:code. **Unknown field names logged verbatim (SEC-02).** | Problem for 400/405/413/415/422 | **None (SEC-03)**, although the contract lists 429 | Never calls a provider. Works with both providers disabled or failing (manual distance). |
| `GET /v1/reference` | No parameters | Template only | 405 problem with `Allow: GET` | None (SEC-03) | None |
| `GET /health` | None | Template only | 405 problem for other methods, HEAD included (SEC-09) | None | Independent of providers, model and snapshots |
| `POST /v1/places/search` | `query` 3–120, no lone surrogates. `language` enum. `near` lat/lon strings with at most 7 decimals, range-checked, no numbers, no `null`, no extra keys. Same transport limits as above. | `query` and `near` never logged. Unknown keys inside `near` are logged as `/near/?`. Outbound URL (which holds `q`, `lat`, `lon`) is never logged, including in exception text. | 422/415/400/413/405 problems. 502 `provider_unavailable`, 504 `provider_timeout`, 429 `rate_limited`, 500 for unexpected errors, with no values in the body | Shared 1 req/s per provider, waiting at most 2 s (http.py:53-66). Provider 429 maps to 429 with no retry. No `Retry-After` header (SEC-04). | Disabled or down gives 502, and the UI falls back to manual distance. Timeout bounded by `asyncio.timeout` (http.py:105-110). |
| `POST /v1/routes` | `origin`/`destination` coordinates as above. Unknown fields such as `via` rejected. | Coordinates never logged | As above, plus 404 `no_route` | As above | Disabled or down gives 502, then manual distance. **Hostile geometry blocks the loop (SEC-01).** Worst-case latency analysed in SEC-07. |
| `GET /v1/vehicles` | `market` ≤ 8, `make` ≤ 60, `model` ≤ 100. Repeated or unknown parameters give 422. Parent required. | Query string never logged. Unknown parameter names logged as `/?`. | 422/405 problems | None (SEC-03) | Snapshot only. Missing files give empty lists with no log line (SEC-06). Invalid files stop startup. |
| `GET /v1/vehicles/search` | `market` ≤ 8, `q` 2–60, no repeats, no unknown parameters | Same as above (tested with place-like text in `q` and as a parameter name) | 422/405 problems | None | Snapshot, as above |
| `GET /v1/energy-prices` | `country` `^[A-Z]{2}$`, `energy_type` enum, no repeats | Same as above | 422/405 problems | None | Snapshot, as above |
| `POST /v1/predictions` | Strict schema. `occupant_count` 10^30 and `1e400` give 422. Unknown fields such as `origin` rejected. Same transport limits. | Only known field names are logged. Others become `/?`. | Problems as for evaluations | None | Model missing or invalid: startup succeeds, then 200 `unavailable` / `model_not_available`. Evaluation unaffected. A model path set explicitly but missing stops startup with an actionable message. |
| Anything else | `/openapi.json`, `/api/v1/...` and unknown paths give 404 problems. No docs routes. | `route: "unmatched"`, no path logged | 404 problem | — | — |

Other checks:
- **CORS:** no `Access-Control-*` headers on any response (stripped in `middleware.py`).
- **API CSP:** `default-src 'none'; frame-ancestors 'none'; base-uri 'none'`, plus nosniff,
  no-referrer, Permissions-Policy, DENY, CORP and `no-store` on every response, including 404, 405,
  413, 415, 422, 500 and 502.
- **Outbound requests:** `follow_redirects=False`, `trust_env=False`, identity encoding only,
  response size capped at 256 KiB (Photon) and 8 MiB (Valhalla). 3xx, 5xx and gzip responses become
  502 after one attempt (existing tests plus mine). The HTTP library's loggers that would record
  URLs (`httpx2` and the five `httpcore2.*` loggers) are exactly the set disabled in
  `http.py:28-35`. I checked this against the installed package's `getLogger` calls.
- **Frontend:** no secret, provider host or `CARPOOL_` setting appears in `frontend/src` (non-test,
  non-generated), `index.html`, `vite.config.ts` or `.env.example`. The only build variable is
  `VITE_API_MODE`. The browser calls only same-origin `/api` and the tile host `tiles.openfreemap.org`
  (`RouteMap.tsx:20`). `localStorage` holds only the locale (`i18n/preference.ts`). `near` comes
  from the chosen place, not `navigator.geolocation`, which is never used.

## Findings

| ID | Severity | Finding | Evidence | Suggested fix |
|---|---|---|---|---|
| SEC-01 | **Medium** (High before any shared deployment) | **Route simplification is super-quadratic and blocks the event loop.** `_douglas_peucker` is O(n²) per pass in the worst case. `simplify` re-runs it with a doubled tolerance until at most 2 000 points remain, so a zigzag geometry costs many O(n²) passes. All of it runs synchronously in the request coroutine, so every other request (health included) waits. The provider may send up to 50 000 points (`_PRE_DECIMATION_LIMIT`) within 8 MiB. The trigger is a faulty, compromised or misconfigured routing host, not the end user. I did not measure real Valhalla routes; normal roads are not this adversarial. | `adapters/geometry.py:52-78`, called from `adapters/valhalla.py:133`. Measured over HTTP with fakes: 500 points 0.06 s, 1 000 0.18 s, 2 000 0.76 s, **4 000 62.16 s, 8 000 232.45 s** (status 200). `simplify` alone: 2 001 points 4.2 s, 2 100 12.78 s, 4 000 64.33 s. Test `test_hostile_route_geometry_is_simplified_quickly` (xfail strict; 4.1 s against a 2 s bound). | Make the cost O(n log n) and bounded. Either use Visvalingam–Whyatt with a heap, or run one Douglas–Peucker pass that records each point's significance and keep the top `max_points`. Lower the pre-decimation limit (for example to 10 000). Also run decoding and simplification off the loop (`anyio.to_thread.run_sync`) so one lookup cannot stall the server. |
| SEC-02 | Low | **`/v1/evaluations` logs unknown field names verbatim.** The lookup and prediction routes replace unknown names with `?`. The evaluation route logs `error.pointer` as sent. A field name is client text: a buggy client serialising a place object, or anyone, can put a place or coordinate in the log. This breaks the ADR-0005 rule "pointer and code only, never the value" in spirit. | `api/routes.py:107-110` and `lookup_routes.py:60-73`. Probe log line: `"errors":["/Rue de la Paix 12 Paris:unknown_field","/trip/48.8566:unknown_field"]`. Test `test_evaluation_unknown_field_names_are_not_logged_verbatim` (xfail strict). | Use the same masking as `invalid_response`, with an allowlist of the evaluation schema's field names, so `/?:unknown_field` is logged. The response body may keep the real pointer, because it goes back to the same client. |
| SEC-03 | Medium (blocks public deployment; R-07 open) | **No per-client rate limiting anywhere.** `openapi.yaml` declares 429 with `Retry-After` for `/v1/evaluations` and `/v1/reference`, but nothing produces it. The only limiter is per provider and shared by everyone, so one client can exhaust place search and routing for all users. | `openapi.yaml:63,82,123-127`. Test `test_no_local_rate_limit_on_non_provider_endpoints` (60 evaluations, all 200). Existing `test_one_caller_can_exhaust_the_shared_provider_budget`. | M5 decision as R-07 requires: a per-client limiter at the edge or in the app before any public or staging deployment. Until then, the contract could say that 429 is "reserved". |
| SEC-04 | Low | **429 answers carry no `Retry-After`, and a provider 429 does not slow us down.** After a provider 429, the next caller reaches the provider 1 s later, which is poor fair-use behaviour toward Photon and FOSSGIS. The shared `RateLimited` response in `openapi.yaml` declares `Retry-After`. | `lookup_routes.py:56-57` (`problem_response` without headers). `http.py:143-144` returns the failure, and the limiter state is unchanged. Test `test_manual_distance_path_survives_provider_outage[429]` shows a single attempt, which is correct. | On a provider 429, move the limiter's next free slot forward by the provider's `Retry-After`, bounded (for example to 60 s), or by a fixed back-off. Send `Retry-After` on our 429. |
| SEC-05 | Medium (deployment) | **No security headers or CSP for the web app.** ADR-0007 §3 requires them on all responses, and ADR-0010 §4 defines the map additions. `index.html` says none is configured, and the frontend README says the built app has never run under that CSP. HSTS (ADR-0007 §2) also depends on a host that does not exist yet. | `frontend/index.html:2-4`, `frontend/README.md:175-180`, `vite.config.ts` (no `headers`). | M5: send the CSP from the host. Add a smoke test that loads the built app with the map under the policy and checks that no CSP violation is reported. Optionally set the same headers on `vite preview`. |
| SEC-06 | Low | **Missing snapshot files start silently.** A missing `markets.json`, `vehicles-*.json.gz` or `energy-prices.json` gives empty lookups with no log line. The user then sees "not covered" rather than "unavailable". An invalid file correctly stops startup, and the route model logs `route_model_unavailable`. | `adapters/snapshots.py:167-168,176,234-235`. Test `test_missing_snapshots_start_silently_with_empty_lookups` (records current behaviour). | Log a `lookup_snapshot_missing` warning with the file name at startup, like the route model does. Consider failing startup in `staging`/`production`. |
| SEC-07 | Low | **Worst-case `/v1/routes` latency is bounded but not by one deadline.** With defaults: the main call takes at most 2 s of limiter wait plus 10 s. An optional call may start up to 7.99 s after the start, then take 2 s of wait plus 5 s, so about 15 s in total. That is under the frontend's 20 s `LOOKUP_TIMEOUT_MS`. But `CARPOOL_VALHALLA_TIMEOUT_SECONDS` accepts up to 60 s, which allows about 62 s, past the frontend timeout, so the server keeps working for a client that has left. SEC-01's CPU time is outside every timeout. | `valhalla.py:61-62,242-264`, `http.py:53-66,105-110`, `config.py` (`1 <= timeout <= 60`), `frontend/src/api/lookups.ts:76`. Analysis only, not measured. | Put one total deadline (for example 15 s) around `find_routes` and drop optional calls when it would be exceeded. Or cap the configured timeout below the client's. |
| SEC-08 | Info | Each provider call creates a new `AsyncClient` (new TCP and TLS connection). Up to five Valhalla calls per lookup each pay a handshake. Not a security issue. | `http.py:129` | One client per provider, closed on shutdown, if latency matters. |
| SEC-09 | Info | `HEAD /health` gives 405. Some load balancers probe with HEAD. | Probe output | Decide with the M5 hosting choice. |

No finding is critical or high under today's use (local and demos only, ADR-0010).

## What I ran (actual results)

From `backend/`:

- `uv run pytest tests/verification/test_security_m4a.py tests/api -q -p no:cacheprovider`:
  **441 passed, 2 xfailed in 99.09s**. The xfails are SEC-01 and SEC-02.
- `uv run pytest tests/verification/test_security_m4a.py -q -p no:cacheprovider --runxfail -k "verbatim or quickly"`:
  2 failed, for the stated reasons. SEC-02: the log line contains
  `"/ZZPLACEQUERYTEXT:unknown_field","/trip/47.1234567:unknown_field"`. SEC-01:
  `AssertionError: 4.1 s`.
- `uv run pytest tests/verification/test_oracle_units.py -q -k never_imports`: 22 passed. The lead
  has already added `test_security_m4a.py` to `BLACK_BOX_MODULES`, and the module reaches only the
  seam.
- `uv run ruff check`: All checks passed. `uv run ruff format --check`: 96 files already formatted.
  `uv run mypy`: Success, no issues found in 93 source files.
- `uv run pip-audit`: **No known vulnerabilities found**. The local package `carpool-eval` was
  skipped because it is not on PyPI. pip-audit printed a warning about the virtualenv path, which is
  the same `.venv`.
- From `frontend/`, `npm audit --omit=dev`: **found 0 vulnerabilities**.
- Scratch probes, not committed:
  - Geometry timings: the figures in SEC-01.
  - Startup behaviour: an invalid `energy-prices.json` gives
    `ConfigurationError: Invalid lookup snapshot: energy-prices.json entry 0: invalid (retrieved_at).`
  - An invalid model logs `{"event":"route_model_unavailable","detail":"model.json is invalid (schema_version)."}`,
    and predictions then answer `200 unavailable/model_not_available`.
  - An explicit missing model path gives
    `CARPOOL_ROUTE_MODEL_PATH must point to an existing file.`
  - Method and 404 problems on every route, and the `1e400`, depth-900 and NaN bodies: as in the
    table.

New tests in `backend/tests/verification/test_security_m4a.py` (83 cases):

- `near` and `query` never appear in logs or problem bodies, for success, connect error, timeout,
  500, 429 and an unexpected exception. The test first asserts that the bias really reached the
  outbound URL.
- An invalid `near` logs pointers and codes only.
- Query strings are never logged.
- Transport-level 415/400/413 (declared and chunked)/405 problems on every POST, and 405 with
  `Allow` on every GET.
- 404 problems for unknown paths.
- Nine hostile JSON bodies on every POST give 400 or 422, never 500, and no provider call.
- Field limits for lookups and predictions, and vehicle-search query limits.
- With both providers disabled, everything except the two lookups works and no provider is called.
- After a Photon or Valhalla outage (connect, timeout, 503, 429), there is one attempt each and the
  manual-distance evaluation still works.
- Route model invalid or missing; snapshot invalid or missing.
- No local rate limit (current behaviour).
- SEC-01 and SEC-02 as xfails.
- No secret or provider host in the frontend; `VITE_API_MODE` is the only build variable.

## What I could not verify

- Real provider behaviour: Photon and Valhalla error shapes, real geometry sizes, and whether real
  long routes trigger the multi-pass cost of SEC-01. No network calls were made.
- The deployed CSP, HSTS, server read/header/idle timeouts and slow-client behaviour (ADR-0007 §4):
  there is no host yet. Whether the OpenFreeMap "liberty" style needs any origin beyond
  `tiles.openfreemap.org` (fonts, sprites) was not checked, because that needs the network.
- I did not start a live server on port 8767. All probes used the in-process ASGI client through
  `create_app`, so uvicorn's own behaviour (access log disabled, no `Server` header) is known from
  `__main__.py:14-22`, not observed.
- Frontend tests were not run. The frontend checks are static reading plus the source scan in the
  test module.
- The full backend suite was not run (the lead runs it).

## Resolution (technical lead, 2026-12-09)

| ID | Outcome |
|---|---|
| SEC-01 | Fixed: Visvalingam-Whyatt with a heap (O(n log n)) and a 10,000-point pre-decimation limit (`adapters/geometry.py`). Measured locally on zigzags: 2,001 points 0.003 s, 8,000 points 0.018 s, 60,001 points 0.024 s. The xfail test now passes as a normal test. Still on the event loop; acceptable at this cost. |
| SEC-02 | Fixed: pointer segments that are not contract property names are logged as `?` (`api/routes.py`); a test keeps the list equal to `openapi.yaml`. |
| SEC-03, SEC-05 | Open, deployment blockers: decide with the M5 hosting choice (rate limiting per client; CSP and security headers for the web app). |
| SEC-04, SEC-06, SEC-07 | Open, low: scheduled with the M5 hardening work. |
| SEC-08, SEC-09 | Accepted (information). |
