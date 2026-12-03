# External Identity Binding (D8)

Documentation HQ: [README](../README.md)

Status: `IMPLEMENTED; PROVIDER VERIFICATION PENDING`. The schema, the resolver,
the audited bind/unbind actions and the fail-closed claim gate are in the tree,
and the provisioning gate has now been measured against the configured database.
Binding a real provider subject, and confirming that production looks like that
database, are still owed.

Scope note: **D8 is implemented; D9 is not closed.** The claim gate landed in the
Python contract, but the BFF is the only authoritative session minter (D6) and
`createSessionCredential` still does not enforce `email_verified` - see
[What D9 does and does not close](#what-d9-does-and-does-not-close).

## The decision

A verified `{iss, sub}` pair resolves to exactly one local account through two
nullable columns on `user` - never through an email address, a directory lookup,
or a just-in-time account creation.

| Option | Verdict |
| --- | --- |
| Resolve by email, or rely on `username == email` | Rejected. The D8 counts found one non-email `admin` row and no email column, so nothing resolves at all; and an email mutates and can be reassigned by the provider, which is exactly how one person assumes another person's account. |
| Endpoint-only exchange with no stored binding | Rejected as the only mechanism. It still needs a binding store to be safe, so the column is the primitive either way; the endpoint is the integration T24 adds on top of it. |
| `(issuer, external_subject)` columns plus a partial unique index | **Accepted.** `sub` is the only claim an identity provider guarantees to be stable and non-reassigned, and scoping by `issuer` stops two providers colliding on the same subject string. |

## Schema

`src/models.py` declares `issuer` and `external_subject` as nullable on `User`,
with a partial unique index on the pair where the subject is present.
`alembic/versions/user_external_identity.py` adds both columns and
`ux_user_external_identity`, on both dialects (`postgresql_where` and
`sqlite_where`), so the constraint is exercised by the dialect the suite runs on
rather than only by the one it does not.

- Both columns stay NULL for password-only accounts. The bootstrap `admin`
  remains unbound and password login is untouched, so an install that never
  enables an IdP behaves exactly as before.
- The index is partial because unbound accounts must never collide with each
  other.
- Uniqueness is per pair, not per subject: two providers may legitimately issue
  the same subject string.
- **Blank halves and the NULL-issuer hole.** The predicate covers
  `external_subject IS NOT NULL` only, and Postgres treats NULLs as distinct, so
  the index alone would allow two rows of `(NULL, 'same-sub')`. That is closed at
  the write boundary instead: `bind_external_identity` rejects a blank or
  whitespace-only `issuer` and `subject`, and the resolver refuses a blank half,
  so this code cannot produce a row with a NULL issuer. The index is a guard
  against concurrent writers, not the only guard.
- The migration is idempotent, because the legacy-adoption path creates tables
  from the model before Alembic adopts them.
- `downgrade()` drops the index before the columns and keeps every row.

## Resolution

`src/saas/identity_binding.py` owns the only server-side path from verified
claims to an account.

| Function | Behaviour |
| --- | --- |
| `resolve_bound_user` | Exact match on both halves of `(issuer, external_subject)`, no normalisation or case folding; refuses unbound subjects and inactive accounts. |
| `resolve_verified_identity` | Runs the `email_verified` gate first, then the lookup. This is the entry point the login flow calls once T24 wires it. |
| `bind_external_identity` / `unbind_external_identity` | Operator actions, audited with the operator's actor. Nothing on the login path can provision or claim an account. |

There is no JIT provisioning: a verified email is not a licence to create or
claim an account, and an unbound subject is refused even when every other claim
is valid.

## Refusal codes

Distinct per failure and per mode, stable enough to log and to assert on. Codes
name the refusal only, never the subject or the address.

| Mode | Code | Condition |
| --- | --- | --- |
| Exchange (`src/saas/identity_contract.py`) | `IDENTITY_EXCHANGE_EMAIL_VERIFICATION_MISSING` | claim absent |
| Exchange | `IDENTITY_EXCHANGE_EMAIL_VERIFICATION_INVALID` | claim is not a boolean (`"true"`, `1`, `"yes"`) |
| Exchange | `IDENTITY_EXCHANGE_EMAIL_NOT_VERIFIED` | claim is explicitly `false` |
| Exchange | `IDENTITY_EXCHANGE_SUBJECT_MISSING` | no usable `sub`; the email fallback was removed |
| Minting (`src/saas/identity_binding.py`) | `SESSION_MINT_EMAIL_VERIFICATION_MISSING`, `SESSION_MINT_EMAIL_VERIFICATION_INVALID`, `SESSION_MINT_EMAIL_NOT_VERIFIED` | the same three conditions at the point where a session would be issued |
| Binding | `EXTERNAL_IDENTITY_UNBOUND`, `EXTERNAL_IDENTITY_INACTIVE`, `EXTERNAL_IDENTITY_INCOMPLETE`, `EXTERNAL_IDENTITY_ALREADY_BOUND`, `EXTERNAL_IDENTITY_UNKNOWN_ACCOUNT` | resolution and binding refusals |

The check is strict on purpose - `isinstance(value, bool)` and `value is not
True`, never `value == True`, which would accept `1`. Before this change the
contract wrote `bool(claims.get("email_verified", False))` into the session
payload, which accepted an unverified address while looking like a check.

## What D9 does and does not close

| Layer | Enforces `email_verified` | Authoritative |
| --- | --- | --- |
| `src/saas/identity_contract.py` (exchange) | yes - missing, non-boolean, false | yes, once T24 calls it |
| `src/saas/identity_binding.py` (mint) | yes - the same three conditions | **no**: the Python `issue_app_session_token` pair is deprecated by D6 |
| `spa-bff/src/oidc-token-verifier.ts` (T20) | yes - boolean `true` only | yes, but it is not routed into a login flow |
| `createSessionCredential` (`spa-bff/src/session.ts`) | **no** | **yes**: the BFF is the only authoritative minter |

So the acceptance criterion "a token with a missing, false or non-boolean claim
mints no session" is not yet satisfied end-to-end: the authoritative minter still
accepts whatever the exchange hands it. There is no live exposure today because
no OIDC flow exists, and the remaining work is T24's mint gate plus routing the
T20 verifier into that flow. Until then D9 stays open.

## Audit

`bind_external_identity` and `unbind_external_identity` accept an `actor` and
emit `external_identity.bind` / `external_identity.unbind` through
`src.audit.audit_log`, with the issuer, the subject and the target user id. A
binding grants an external identity access to a real account, so who performed
it belongs in the trail.

Refusals are recorded too - `success: false`, the refusal code, and the operator
- and change no state. A duplicate, unknown or incomplete attempt is exactly the
shape an investigation needs, so it must not disappear into an exception the
caller might swallow.

These two functions are the only writers of `issuer` and `external_subject`
today. Any future writer - JIT provisioning, an admin route - must inherit the
blank-half validation above, because the partial index cannot reject
`(NULL, 'sub')`; that invariant is stated here so it is not rediscovered the
hard way.

## Provisioning gate

The D8 row required the read-only counts **before** implementation. The first
attempt could not run: `deploy/docker/.env` points at Supabase project
`tpzubkjozpfwljjuiahr`, and on 2026-12-02 the pooler answered
`FATAL: (ENOTFOUND) tenant/user okr_app.tpzubkjozpfwljjuiahr not found`. That
project was paused - an alpha environment, not production - and after it was
resumed the counts ran successfully.

Measured 2026-12-02 against `public."user"` in a single read-only transaction:

| Check | Result |
| --- | --- |
| rows | 1 |
| `username LIKE '%@%'` | 0 |
| normalized-username collisions | 0 |
| non-lowercase or padded usernames | 0 |
| active rows | 1 |
| columns | `id, username, password_hash, must_change_password, password_changed_at, display_name, role, manager_id, team_id, created_at, is_active, token_version` |
| `email` / `external_subject` / `issuer` column | absent / absent / absent |
| `alembic_version` | `backend_security_state_tables` |
| usernames | `admin` |

The invariant holds: the only account is the non-email bootstrap admin, no row
carries an email column, and the schema sits exactly one revision behind this
migration - `backend_security_state_tables` is its `down_revision`. The caveat
that must travel with these numbers: this is the **alpha** database, so they
prove the pre-migration shape of that environment, not of production.

The queries, which are safe to re-run at any time:

```sql
SET LOCAL transaction_read_only = on;
SET LOCAL statement_timeout = '25000ms';
SELECT version_num FROM alembic_version;
SELECT count(*) FROM public."user";
SELECT count(*) FROM public."user" WHERE username LIKE '%@%';
SELECT count(*) FROM (
  SELECT lower(btrim(username)) AS n FROM public."user"
  GROUP BY 1 HAVING count(*) > 1
) AS dupes;
SELECT count(*) FROM public."user" WHERE username <> lower(btrim(username));
SELECT column_name FROM information_schema.columns
 WHERE table_schema = 'public' AND table_name = 'user'
 ORDER BY ordinal_position;
```

## Tests

`tests/test_identity_binding.py` covers resolution, issuer scoping, inactive
accounts, the no-JIT property, the mint-mode matrix, the audit emission of
bind/unbind, and the migration itself (columns, partial index, duplicate
rejection, many unbound accounts, downgrade).
`tests/test_saas_identity_contract.py` covers the exchange-mode matrix, and
`tests/test_database_integrity.py` proves the migration chain applies to a fresh
database and adopts a legacy one without Alembic tracking.

## Still owed

1. **Provider verification.** Bind a real subject and run the flow against the
   customer's IdP. The `email_verified` guarantee, and whether a fallback is
   needed at all, are answered there, not here.
2. **Production shape.** Re-run the counts above against production when it
   exists; the numbers recorded here are the alpha environment's.
3. **T24.** Carry the exchange over the signed hop, add the BFF mint gate - which
   is what actually closes D9 - and ship D4's controls with it. The signed-hop
   route now exists (`POST /v1/internal/identity/exchange`) and the BFF client
   and login transaction are in place; the `/session/oidc/*` routes stay
   unregistered until they can land with the verifier and D4's controls in the
   same change, so no login path is exposed before it can be checked.

## The OIDC login path

The BFF half of the exchange is built so far; the routes are deliberately not
registered yet. The properties of the pieces that exist:

- **The transaction is encrypted, not merely signed.** `oidc-transaction.ts`
  carries state, nonce and the RFC 7636 S256 verifier in one AES-256-GCM cookie
  scoped to `Path=/api/session/oidc`, `HttpOnly`, `SameSite=Lax`. Signing alone did
  not meet the D2 edge case: an HMAC proves the payload was not edited but leaves
  it readable, so a stolen cookie yielded the verifier. Now a fresh random 96-bit
  nonce is generated per seal (GCM fails catastrophically on reuse), the purpose is
  bound as AAD, the tag replaces the HMAC, and bad tag, wrong key or truncation all
  throw one `OIDC_TRANSACTION_INVALID` so the caller fails closed and clears the
  cookie. The key is dedicated (`OKR_OIDC_TRANSACTION_KEY`), never the session or
  client secret, so rotation invalidates only short-lived login attempts. The path
  is the public one, not the BFF's `/session/oidc`: cookies live on the spa-web
  origin and the browser only ever requests the passthroughs, so an internal path
  would be stored and never sent. `Lax` is required rather than incidental: the IdP
  returns by top-level GET, and `Strict` would drop the cookie on every login. The
  return path is normalized to a same-origin absolute path after percent-decoding,
  so `//host`, `/\host`, `/%2fevil`, absolute URLs and control characters all
  collapse to `/`; an open redirect on the login return path is the cheapest phish
  available. It is also inside the ciphertext, so a query parameter cannot steer
  the callback.
- **The callback is cross-site by protocol, and is exempt from origin rejection.**
  That is the third member of this family, after `SameSite=Lax` and the public
  cookie path. The IdP's redirect back is a cross-site top-level GET, so
  `Sec-Fetch-Site: cross-site` arrives on a legitimate login; wiring the D4 origin
  guard onto `/api/session/oidc/callback` would break every login. Origin rejection
  applies to `/api/session/oidc/authorize` (same-origin initiation from the SPA) and
  to login and logout. The callback's CSRF defence is the single-use `state` bound
  to the transaction cookie: a forged callback fails because the query `state` does
  not match the cookie's, or there is no cookie at all. The acceptance test is that
  a cross-site GET with a valid `state` succeeds while a mismatched or absent
  `state` fails closed.
- **`email_verified` crosses the hop un-coerced.** The BFF forwards the claim
  exactly as the token asserted it, including its absence. A BFF that normalized
  `"true"` to `true`, or a missing claim to `true`, would defeat the backend gate
  before it ran. The client test pins this by asserting the raw string on the wire
  and that an absent claim produces no key at all.
- **The exchange returns the `me` projection, not just an id.** The success payload
  is `{"user": AuthUserView}` - the same shape `/v1/auth/me` serves - so the BFF
  feeds it straight into `normalizeSessionUser` and the mint with no second lookup
  and no window for the account to change between resolution and mint. `role` and
  `token_version` come from the row, never from the ID token, so an identity
  provider cannot assert its own privilege. Refusals still carry a bare code.
- **A row without a display name is named by its username.** `display_name` is
  nullable and the BFF refuses to mint a session without one, so the rule lives in
  one builder, `backend_app/session_projection.py`, used by `/v1/auth/login`,
  `/v1/auth/me` and the exchange. The three routes used to disagree: login passed
  the raw serializer through and failed `AuthUserView` validation (a 500 on a valid
  credential), `me` substituted an empty string (which validates but the BFF then
  refuses), and only the exchange substituted the username. The username is
  deterministic, unique and always present; a row that has none is refused rather
  than projected. `tests/test_session_projection.py` pins the rule on the builder
  and asserts login and me return the same projection; removing the fallback makes
  six of those tests fail.
- **Non-oracle is a property of the whole path.** The exchange endpoint is already
  non-oracle, but the callback decides what the browser learns. Binding refusals
  (`EXTERNAL_IDENTITY_UNBOUND`, inactive, unknown account) must collapse to one
  generic login failure at the browser boundary, with the distinct code kept in
  logs and audit; only the claim-gate refusals may surface as an actionable
  message, because `email_verified` is a property of the token, not of the
  account.

Three acceptance tests decide the callback, and each is written to pin the
mechanism rather than the outcome:

1. **The origin exemption is surgical.** A cross-site GET to `/callback` with valid
   state succeeds, *and* a cross-site request to `/authorize`, login and logout is
   refused. Only the first half would still pass if the guard had been disabled
   everywhere, which is the failure this test exists to catch.
2. **The replay fails at the code, not the cookie.** A captured cookie is opened
   and its state asserted equal to the query state, then the exchange is asserted
   to return `invalid_grant`, and only then is the callback asserted to fail
   closed. Asserting the failure alone could pass because the cookie was refused
   for an unrelated reason, which would prove nothing about the boundary that
   actually enforces single use.
3. **Both halves of the oracle rule.** Binding refusals produce one generic
   browser failure with the distinct code in the log, and the claim refusal stays
   specific and actionable. Collapse tested without its exception would let the
   actionable "verify your email" path be swallowed by the generic one.

Two composition points the routes must also be tested on, because the unit proofs
do not reach them:

- **The verifier is in front of claim trust, and the test proves it by end-to-end
  rejection.** The D1 verifier's own tests prove the verifier works; they do not
  prove the callback calls it. "Imported" is not "invoked". A callback driven with
  a bad-signature ID token, an `alg: none` token and an HS* token must fail the
  whole path closed - that is what places the verifier before the claims rather
  than beside them.
- **The logout CSRF gate needs its client half in the same change.** A BFF that
  requires `X-XSRF-TOKEN` on `/session/logout` while the SPA client does not send it
  fails logout for every user; the backend-proxy calls already send it, and the
  session-logout client call must be updated in the same PR. A gate whose client
  half is missing is an outage, not a control.
- **Dark now means config-gated, not unregistered.** The guardrail moved when the
  routes landed: with `config.oidc` unset, `/api/session/oidc/*` must report
  disabled rather than present a login surface. The all-or-nothing config is the
  exposure boundary, so it is the thing the test pins.
