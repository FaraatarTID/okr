"""The signed envelope, proven slot by slot against one table shared with the BFF.

Two findings landed here. The first was that `_verify_request_signature` signed
`request.url.path` only, so a query could be rewritten on the BFF-to-backend hop. The
second is the same defect one level out: `x-okr-client-ip` (the key for the per-client
rate limit and the login lockout) and `x-okr-idempotency-key` (retry or new request)
were forwarded and acted on without being signed.

The durable part is `test_every_signed_slot_is_covered`: it derives the slot list from
the payload itself, so adding a slot without covering it here fails rather than passing
silently. The vectors then pin the exact bytes in both languages.
"""

from __future__ import annotations

import hashlib
import hmac
import json
from pathlib import Path
from typing import Any

import pytest

from src.utils.crypto_utils import (
    ABSENT_CONTEXT_VALUE,
    SIGNED_CONTEXT_HEADERS,
    body_digest_hex,
    canonical_context_string,
    canonical_query_string,
    canonical_signing_payload,
)

VECTORS_PATH = Path(__file__).parent / "fixtures" / "signing_envelope_vectors.json"
_VECTORS = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))

CONTEXT_CASES = _VECTORS["context_cases"]
CANONICAL_CASES = _VECTORS["canonical_cases"]
SIGNATURE_CASES = _VECTORS["signature_cases"]


def _payload_for(case: dict) -> str:
    return canonical_signing_payload(
        method=case["method"],
        path=case["path"],
        query=case["query"],
        context=case["context"],
        timestamp=case["timestamp"],
        nonce=case["nonce"],
        body_digest=body_digest_hex(case["body"].encode("utf-8")),
        session_id=case["session_id"],
        session_actor=case["session_actor"],
    )


def test_every_signed_slot_is_covered() -> None:
    """The payload's slot list and the tamper matrix below cannot drift apart.

    Adding a slot to `canonical_signing_payload` without adding a row to
    `TAMPER_CASES` fails here. That is the guard the query finding lacked: the payload
    grew by inspection, not by a list that had to stay complete.

    Scope note, because the name overstates it: `TAMPER_CASES` covers the slots a
    *caller* supplies directly — the query and the forwarded context block. The method,
    path, timestamp, nonce, body digest and the two session assertions are folded in by
    the builder itself and are exercised against a running backend in
    `tests/test_backend_request_signing.py` instead, where each has a test that mutates
    exactly that slot and a positive control proving the untampered request would
    otherwise have been accepted. The labels asserted below are what makes that split
    enforceable: a new slot appears here as an unexpected label and fails the list
    comparison, which is the moment to decide which of the two suites owns it.
    """

    baseline = SIGNATURE_CASES[0]
    labels = [line.split(":", 1)[0] for line in _payload_for(baseline).split("\n")]

    assert labels == [
        "GET",
        "/v1/jobs",
        "query",
        "context",
        "1700000000",
        "0123456789abcdef",
        body_digest_hex(b""),
    ]
    assert {name for name in TAMPER_CASES} == {"query", "context"}


@pytest.mark.parametrize(
    "case", CONTEXT_CASES, ids=[case["name"] for case in CONTEXT_CASES]
)
def test_the_context_block_names_every_header_in_a_fixed_order(case: dict) -> None:
    assert canonical_context_string(case["headers"]) == case["canonical"]


def test_an_absent_header_cannot_be_passed_off_as_a_present_one() -> None:
    """The absent marker and a real value cannot encode to the same bytes."""

    absent = canonical_context_string({"x-okr-client-ip": None})
    literal = canonical_context_string({"x-okr-client-ip": ABSENT_CONTEXT_VALUE})

    assert absent != literal
    assert canonical_context_string({}) == absent
    # Dropping a signed header changes the payload, so it cannot be replayed unsigned.
    assert canonical_context_string({"x-okr-client-ip": "203.0.113.7"}) != absent


@pytest.mark.parametrize(
    "case", CANONICAL_CASES, ids=[case["name"] for case in CANONICAL_CASES]
)
def test_the_canonical_query_string_ignores_order_and_keeps_the_encoding(
    case: dict,
) -> None:
    assert canonical_query_string(case["raw"]) == case["canonical"]


@pytest.mark.parametrize(
    "case", SIGNATURE_CASES, ids=[case["name"] for case in SIGNATURE_CASES]
)
def test_the_payload_and_the_signature_match_the_pinned_bytes(case: dict) -> None:
    payload = _payload_for(case)

    assert payload == case["payload"]
    signature = hmac.new(
        case["secret"].encode("utf-8"), payload.encode("utf-8"), hashlib.sha256
    ).hexdigest()
    assert signature == case["signature"]


# One row per signed slot: mutate exactly that input and the signature must change.
TAMPER_CASES: dict[str, dict[str, Any]] = {
    "query": {"query": "?limit=999"},
    "context": {"context": {"x-okr-idempotency-key": "idem-attacker"}},
}


@pytest.mark.parametrize("slot", sorted(TAMPER_CASES))
def test_mutating_any_single_signed_slot_breaks_the_signature(slot: str) -> None:
    case = SIGNATURE_CASES[0]
    secret = case["secret"]
    baseline = hmac.new(
        secret.encode("utf-8"), _payload_for(case).encode("utf-8"), hashlib.sha256
    ).hexdigest()
    overrides = TAMPER_CASES[slot]
    mutated_payload = canonical_signing_payload(
        method=case["method"],
        path=case["path"],
        query=overrides.get("query", case["query"]),
        context=overrides.get("context", case["context"]),
        timestamp=case["timestamp"],
        nonce=case["nonce"],
        body_digest=body_digest_hex(case["body"].encode("utf-8")),
        session_id=case["session_id"],
        session_actor=case["session_actor"],
    )
    mutated = hmac.new(
        secret.encode("utf-8"), mutated_payload.encode("utf-8"), hashlib.sha256
    ).hexdigest()

    assert mutated != baseline, f"mutating the {slot} slot left the signature valid"


def test_a_header_value_cannot_inject_a_slot() -> None:
    # Hex encoding of the whole block removes every newline, so no header value can add
    # a line, a delimiter or a second context entry.
    payload = canonical_signing_payload(
        method="POST",
        path="/v1/goals",
        timestamp="1700000000",
        nonce="0123456789abcdef",
        body_digest="deadbeef",
        context={"x-okr-idempotency-key": "a\nsession_id:2d"},
    )

    assert payload.count("\n") == 6
    assert "session_id:" not in payload


def test_the_context_header_list_is_the_contract() -> None:
    """The names the backend signs are the names the BFF signs. Same tuple, same order."""

    assert SIGNED_CONTEXT_HEADERS == ("x-okr-client-ip", "x-okr-idempotency-key")
