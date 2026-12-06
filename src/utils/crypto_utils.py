"""Shared cryptographic helpers for request signing."""

from __future__ import annotations

from collections.abc import Mapping
import hashlib


# Headers that carry a decision the backend acts on but that the route signature does
# not otherwise cover. They travel in the payload's `context` slot.
#
# `x-okr-client-ip` keys both the per-client rate limit and the login lockout, and
# `x-okr-idempotency-key` decides whether a mutation is a retry or a fresh request.
# Both crossed the BFF-to-backend hop unsigned, so a rewrite there changed an
# enforcement decision without invalidating the signature.
#
# The remaining forwarded headers are bound by the route signature already
# (`x-okr-session-id` and `x-okr-session-actor` have their own slots) or fail closed
# against a value the backend re-derives: `x-okr-actor` is compared with the resolved
# account id in `verify_session`, `x-okr-token-version` with the stored version in
# `_resolve_actor_scope`, and `x-okr-role` / `x-okr-roles` with the resolved role in
# `validate_forwarded_role_claims`.
#
# Adding a name here is a payload change: the BFF and the backend must ship together.
SIGNED_CONTEXT_HEADERS: tuple[str, ...] = (
    "x-okr-client-ip",
    "x-okr-idempotency-key",
)

# What an absent header looks like in the payload. A present value is hex-encoded, so
# "-" cannot collide with one: a literal "-" header value encodes as the hex "2d".
ABSENT_CONTEXT_VALUE = "-"


def body_digest_hex(body: bytes) -> str:
    """Return the hex-encoded SHA-256 digest of *body*."""
    return hashlib.sha256(body or b"").hexdigest()


def canonical_context_string(headers: Mapping[str, object] | None = None) -> str:
    """Return the signed form of the forwarded context headers.

    Every name in `SIGNED_CONTEXT_HEADERS` is emitted, in that fixed order, whether or
    not the request carries it. Emitting one conditionally would give a request two
    possible payloads, and the omitted form is the one worth forging: dropping a signed
    header has to break the signature as well, not only changing its value.

    The names are declared here and again in `spa-bff/src/signing.ts` on purpose. A
    shared document would be a third artefact to drift; the shared fixture under
    `tests/fixtures/` is what actually holds the two implementations together.
    """

    source = headers or {}
    parts: list[str] = []
    for name in SIGNED_CONTEXT_HEADERS:
        raw = source.get(name)
        value = ABSENT_CONTEXT_VALUE if raw is None else str(raw).encode("utf-8").hex()
        parts.append(f"{name}={value}")
    return "\n".join(parts)


def canonical_context_hex(headers: Mapping[str, object] | None = None) -> str:
    """The context block as the payload carries it: one hex-encoded slot."""
    return canonical_context_string(headers).encode("utf-8").hex()


def canonical_query_string(raw_query: str) -> str:
    """Return the order-insensitive form of a raw query string.

    The pairs are sorted while still encoded rather than decoded and re-encoded: the
    BFF and the backend would each have to agree on every percent-encoding decision,
    and a difference there becomes a signature mismatch nobody can debug. Sorting the
    encoded pairs is enough to make parameter order irrelevant, which is the only
    normalisation a proxy performs in practice.

    Hex encoding happens when the value enters the payload, so a query cannot inject a
    line break or a delimiter into a slot.
    """

    raw = str(raw_query or "").strip()
    if raw.startswith("?"):
        raw = raw[1:]
    segments = [segment for segment in raw.split("&") if segment]
    # Byte order, so Python and TypeScript sort identically even for non-ASCII input.
    segments.sort(key=lambda segment: segment.encode("utf-8"))
    return "&".join(segments)


def canonical_signing_payload(
    *,
    method: str,
    path: str,
    timestamp: str,
    nonce: str,
    body_digest: str,
    query: str = "",
    context: Mapping[str, object] | None = None,
    session_id: str | None = None,
    session_actor: str | None = None,
) -> str:
    """Build the canonical payload string for HMAC request signing.

    Two slots exist because a signature used to cover less than the request it
    authorized:

    - `query` was missing, so filters and scope parameters on a GET could be rewritten
      on the BFF-to-backend hop without invalidating the signature.
    - `context` was missing, so `x-okr-client-ip` (rate limit and login lockout key)
      and `x-okr-idempotency-key` (retry or new request) could be rewritten the same
      way, changing an enforcement decision rather than a routing one.

    Both blocks are hex-encoded, so no header value or query can add a slot or a line.
    """
    parts = [
        str(method or "").strip().upper(),
        str(path or "/").strip() or "/",
        f"query:{canonical_query_string(query).encode('utf-8').hex()}",
        f"context:{canonical_context_hex(context)}",
        str(timestamp or "").strip(),
        str(nonce or "").strip(),
        str(body_digest or "").strip(),
    ]
    if session_id is not None or session_actor is not None:
        # Encode both optional values in fixed, labeled slots whenever either is
        # present. Hex avoids newline/delimiter ambiguity for opaque identifiers.
        sid = str(session_id).encode("utf-8").hex() if session_id is not None else "-"
        actor = (
            str(session_actor).encode("utf-8").hex()
            if session_actor is not None
            else "-"
        )
        parts.extend([f"session_id:{sid}", f"session_actor:{actor}"])
    return "\n".join(parts)
