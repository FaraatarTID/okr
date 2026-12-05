"""Shared cryptographic helpers for request signing."""

from __future__ import annotations

import hashlib


def body_digest_hex(body: bytes) -> str:
    """Return the hex-encoded SHA-256 digest of *body*."""
    return hashlib.sha256(body or b"").hexdigest()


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
    session_id: str | None = None,
    session_actor: str | None = None,
) -> str:
    """Build the canonical payload string for HMAC request signing.

    The query travels in its own slot: without it, a signature covered the route but
    not the filters, so anything on the BFF-to-backend hop could rewrite `?limit=` or a
    scope parameter and still present a valid signature.
    """
    parts = [
        str(method or "").strip().upper(),
        str(path or "/").strip() or "/",
        f"query:{canonical_query_string(query).encode('utf-8').hex()}",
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
