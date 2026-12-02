# External Identity Binding (D8)

Documentation HQ: [README](../README.md)

Status: `IMPLEMENTED; VERIFICATION PENDING`. The schema, the resolver and the
fail-closed claim gate are in the tree. Binding a real provider subject and
re-running the provisioning counts against the target deployment are not done,
and the migration is now the thing CI exercises on every run.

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
`ux_user_external_identity`.

- Both columns stay NULL for password-only accounts. The bootstrap `admin`
  remains unbound and password login is untouched, so an install that never
  enables an IdP behaves exactly as before.
- The index is partial because unbound accounts must never collide with each
  other.
- Uniqueness is per pair, not per subject: two providers may legitimately issue
  the same subject string.
- The migration is idempotent, because the legacy-adoption path creates tables
  from the model before Alembic adopts them.
- `downgrade()` removes the columns and keeps every row.

## Resolution

`src/saas/identity_binding.py` owns the only server-side path from verified
claims to an account.

| Function | Behaviour |
| --- | --- |
| `resolve_bound_user` | Exact match on both halves of `(issuer, external_subject)`; refuses unbound subjects and inactive accounts. |
| `resolve_verified_identity` | Runs the `email_verified` gate first, then the lookup. This is the entry point the login flow calls once T24 wires it. |
| `bind_external_identity` / `unbind_external_identity` | Operator actions. Nothing on the login path can provision or claim an account. |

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

Before this change the contract wrote `bool(claims.get("email_verified", False))`
into the session payload, which accepted an unverified address while looking
like a check.

## Tests

`tests/test_identity_binding.py` covers resolution, issuer scoping, inactive
accounts, the no-JIT property, the mint-mode matrix, and the migration itself
(columns, partial index, duplicate rejection, many unbound accounts, downgrade).
`tests/test_saas_identity_contract.py` covers the exchange-mode matrix, and
`tests/test_database_integrity.py` proves the migration chain applies to a fresh
database and adopts a legacy one without Alembic tracking.

## Still owed

1. Re-run the read-only provisioning counts on the target deployment. The D8 row
   requires it before implementation, and it has not been run from this
   workspace.
2. Bind a real subject and verify the flow against the customer's IdP. The
   `email_verified` guarantee, and whether a fallback is needed at all, are
   answered there, not here.
3. T24 adds the endpoint that carries verified claims over the signed hop. This
   change deliberately adds no route, so the operation manifest, the BFF
   allowlist and the auth matrix are unchanged.
