# BFF Security Boundary Review

Documentation HQ: [README](../README.md)

Status: `IMPLEMENTED WITH RESIDUAL REVIEW` for P0-03.

This is a repository-grounded control review for the pre-SaaS BFF boundary. It
is not a penetration test or an independent security audit.

## Observed controls

| Control | Owner | Evidence | Assessment |
|---|---|---|---|
| Signed BFF-to-backend requests | `spa-bff` and backend API | `buildBackendSecurityHeaders` used for proxy and session validation calls; payload slots enumerated in `SIGNED_CONTEXT_HEADERS` and pinned by `tests/test_signing_envelope_contract.py` | Backend can reject unsigned or tampered edge requests, including a rewritten filter, a rewritten forwarded client IP, and a rewritten idempotency key |
| Session token integrity and expiry | `spa-bff` | `issueSessionToken` and `readSessionUserFromCookie` use configured secret and TTL | Cookie contents are not trusted without verification |
| Browser cookie protection | `spa-bff` | Session cookie is HttpOnly; cookies use SameSite policy and configurable Secure flag | Browser scripts cannot read the session cookie |
| CSRF protection | `spa-bff` | Double-submit token required for state-changing actor-scoped requests | Read-only POST routes are explicitly excluded from CSRF requirement |
| Actor binding | `spa-bff` and backend API | Session actor replaces mismatched attempted actor; backend receives signed actor headers and rejects mismatched forwarded `X-OKR-Role` / `X-OKR-Roles` claims | Client cannot select a different actor or role through a conflicting header |
| Session revocation handling | `spa-bff` | `/session/me` clears cookies and returns 401 on backend validation rejection | Revoked sessions fail closed |
| Backend outage handling | `spa-bff` | `/session/me` returns bounded 503 and does not serve stale authenticated data | Availability failure is distinct from authorization success |
| Route exposure | `spa-bff` | Generated allowlist, actor-required metadata, and OpenAPI operation-ID mapping | Unlisted or undocumented browser paths are rejected before proxying |
| Download contract preservation | `spa-bff` | Proxy preserves client `Accept`, upstream binary bytes, `Content-Type`, and `Content-Disposition` | Documented binary downloads remain usable through the BFF |

## Evidence captured

- `npm run check:allowlist` passed with 44 routes.
- `npm --prefix spa-bff test` passed with 22 test files and 324 tests (measured 2026-12-06; the count grows with every new test, so re-measure rather than trust this figure).
- OpenAPI drift, generated SPA/BFF types, BFF allowlist, SPA operation manifest, and direct-fetch boundary checks are enforced by the contract-quality CI lane. See [openapi-contract-synchronization.md](openapi-contract-synchronization.md).
- Backend mutation API and dual-mode parity coverage passed: `tests/test_backend_mutation_api.py` (120 tests) and `tests/test_dual_mode_parity.py` (61 tests), measured 2026-09-29. The earlier figure of 128 could not be reproduced from any combination of files, so it has been replaced by the measured per-file counts.
- Backend ingress security regression passed: `tests/test_backend_private_ingress_enforcement.py` (6 tests, signed requests and replay protection) and `tests/test_forwarded_role_claims_fail_closed.py` (11 tests, forwarded role-claim enforcement, which fails closed as of 2026-09-29).
- The signed payload slots are now observable on a running release, not only in unit tests. `scripts/security_parity_probe.py` gained `--signing-secret-file`: with a service token and that secret it computes a genuinely valid signature and tampers with one signed payload slot at a time. Against a stack that verifies only the method, path and body, `adding <header> after signing is refused` fails because the tampered request is accepted; the same-value row fails too, which is what stops the rewriting row from being credited to a comparison it never made. Recorded as a capture note when the secret is absent, rather than left to be inferred from a missing check.
- Both signed slots are covered, not just the header one. The query slot gets the same treatment — matched accepted, part added refused, value rewritten refused (credited only when the matched case was accepted), and a reordered-but-equivalent query accepted, because sorting encoded pairs is the normalisation and a raw-string compare would report a false regression on any proxy that reorders parameters. `tests/test_signing_envelope_contract.py` pins the payload builder; only the probe proves the running backend compares the slot, which is why the `signingquery` control exists. Verified against a live backend: all 15 `request_signing` checks pass, with the signature gate's refusals distinguishable from the actor gate's 401.
- The probe is now invoked by a lane rather than only by hand. `.github/workflows/security-parity-evidence.yml` is dispatch-only — it needs a live stack, a login and a service token, so it cannot run on a pull request — and it uploads one artifact per control plus a summary. Its verdict separates a regression (probe exit 1, fatal, naming the control) from a control it could not reach (exit 3, a warning that names the unset target). That split is the point: `request_signing` is unobservable without a backend address, and the backend binds to loopback by default, so failing on a blind spot would make the ordinary outcome red and drain the signal out of the case that matters. A green run without `OKR_PARITY_SIGNING_SECRET` is still not evidence about the signed slots, and the summary says so.
- Live Compose baseline showed the BFF and backend processes running independently.

## Which forwarded inputs are signed, and why the rest are not

The signature is only as complete as the list of inputs it folds in, and that list grew
twice by inspection rather than by a record — first for the query string, then for the
forwarded client IP and idempotency key. It is written down here so the next input has a
place to be declared, and `tests/test_signing_envelope_contract.py` fails if a payload
slot is added without a matching case in its tamper matrix.

| Forwarded input | Signed? | What stops a rewrite on the hop |
|---|---|---|
| method, path, query | yes | payload slots `METHOD`, `PATH`, `query <hex>` |
| body | yes | payload slot `BODY_DIGEST` |
| timestamp, nonce | yes | payload slots `TIMESTAMP`, `NONCE`, plus nonce replay rejection |
| `x-okr-session-id`, `x-okr-session-actor` | yes | payload slots `session_id`, `session_actor` |
| `x-okr-client-ip` | yes | payload slot `context`; keys the per-client rate limit and the login lockout |
| `x-okr-idempotency-key` | yes | payload slot `context`; decides retry versus new request |
| `x-okr-actor` | no | compared with the actor resolved from the signed session in `verify_session` (401 `Session actor mismatch.`) |
| `x-okr-token-version` | no | must equal the stored version in `_resolve_actor_scope`; a stale or forged value is 401 |
| `x-okr-role`, `x-okr-roles` | no | compared with the resolved role in `validate_forwarded_role_claims`, which fails closed when scope is unavailable |

The three unsigned headers are unsigned on purpose rather than by omission: each is
checked against a value the backend re-derives from state the caller cannot reach, so
rewriting one produces a rejection instead of a privilege. Signing them as well would
add payload churn without changing the outcome. `x-okr-client-ip` and
`x-okr-idempotency-key` had no such re-derivation — the backend simply believed them —
which is why they moved into the payload.

`x-okr-client-ip` is also overwritten at the edge (`proxy_set_header X-OKR-Client-IP
$remote_addr` in [`deploy/nginx.conf`](../deploy/nginx.conf)), so its value never
originates with the caller in the documented topology. Signing it is defence in depth
for the BFF-to-backend hop, which is the one hop where the value is forwarded rather
than replaced.

## Residual risks and required follow-up

- Production secret rotation and key-version overlap need an operational rehearsal.
- Deployment-origin settings need environment-specific review. Origin validation is implemented one hop earlier, in `spa-web`, not in `spa-bff`: `rejectCrossOrigin` ([`spa-web/src/lib/origin-guard.ts`](../spa-web/src/lib/origin-guard.ts)) refuses a request whose `Sec-Fetch-Site` is neither `same-origin` nor `none`, and falls back to comparing `Origin` against `Host`/`X-Forwarded-Host` when that header is absent. It is wired to `/api/backend/[...path]`, `/api/session/login` and `/api/session/logout`, which are the only handlers the browser reaches. `spa-bff` itself still consults no request header, so origin trust rests on the browser never reaching it directly — the private-network ingress rule, not an origin control. That is why this is a topology question for review rather than a tuning task. A caller sending neither header is allowed deliberately (curl, SLO and smoke probes), because a browser sends at least one on every cross-site POST.
- Rate limiting is **implemented**, as a coarse flood backstop rather than the authoritative control. `FixedWindowLimiter` ([`spa-bff/src/rate-limit.ts`](../spa-bff/src/rate-limit.ts)) keys on the private `x-okr-client-ip` header and runs in `onRequest`, so a refused request costs no body parse and no signed backend hop; defaults are a 60 s window, 60 requests for the login bucket, 600 for the session bucket, and at most 10 000 tracked keys (`DEFAULT_RATE_LIMIT`, [`spa-bff/src/config.ts`](../spa-bff/src/config.ts)). Two limits are accepted rather than hidden: state is per process, so N replicas multiply the ceiling and a restart resets it, and there is still no measured production-like traffic evidence or owner-approved threshold. The authoritative shared limits remain the backend's per-client-IP budget and login lockout, which the BFF's forwarded client IP lets the backend apply. The OIDC routes are not covered because they do not exist yet; T24 owns that integration.
- Tenant-context propagation is deferred until the canonical SaaS boundary is approved.
- Removing or thinning the BFF still requires rollback and security-parity evidence.

**Correction (2026-11-18):** the rate-limit bullet above previously read *"not implemented … no threshold to tune"*, and
the origin bullet said validation was *"not implemented"* without saying where the control actually lives. Both were
still quoting the pre-D4 state after the controls landed. The two bullets above are now checked against the code —
the rate-limit capture (now archived in the `archive/enterprise-saas-baseline` tag) had already recorded the same correction in its `since_capture` block, which is why
only the prose had drifted — and against the D4 register in [REMAINING_ENGINEERING_PLAN.md](REMAINING_ENGINEERING_PLAN.md).

## Decision impact

The observed controls support retaining `spa-bff` as a separate pre-SaaS browser
boundary. They do not approve permanent topology, SaaS tenant isolation, or BFF
removal.
