"""The signed payload covers the query string, from one table shared with the BFF.

The reported gap was that `_verify_request_signature` signed `request.url.path` only,
so filters and scope parameters on a GET could be rewritten on the BFF-to-backend hop
without invalidating the signature. The fix puts the canonical query in its own slot;
these vectors pin the wording of that slot in both languages.
"""

from __future__ import annotations

import hashlib
import hmac
import json
from pathlib import Path

import pytest

from src.utils.crypto_utils import (
    body_digest_hex,
    canonical_query_string,
    canonical_signing_payload,
)

VECTORS_PATH = Path(__file__).parent / "fixtures" / "signing_query_vectors.json"
_VECTORS = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))

CANONICAL_CASES = _VECTORS["canonical_cases"]
SIGNATURE_CASES = _VECTORS["signature_cases"]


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
def test_the_payload_carries_the_query_in_its_own_slot(case: dict) -> None:
    payload = canonical_signing_payload(
        method=case["method"],
        path=case["path"],
        query=case["query"],
        timestamp=case["timestamp"],
        nonce=case["nonce"],
        body_digest=body_digest_hex(case["body"].encode("utf-8")),
        session_id=case["session_id"],
        session_actor=case["session_actor"],
    )

    assert payload == case["payload"]
    signature = hmac.new(
        case["secret"].encode("utf-8"), payload.encode("utf-8"), hashlib.sha256
    ).hexdigest()
    assert signature == case["signature"]


def test_a_query_cannot_inject_a_line_or_a_slot() -> None:
    # %0A stays encoded, and hex encoding of the canonical form removes every
    # newline, so the query cannot add parts to the payload.
    payload = canonical_signing_payload(
        method="GET",
        path="/v1/jobs",
        query="?a=1%0Asession_id:%2D",
        timestamp="1700000000",
        nonce="0123456789abcdef",
        body_digest="deadbeef",
    )

    assert payload.count("\n") == 5
    assert "session_id:" not in payload
