"""bcrypt's 72-byte limit, and the two failures it used to produce.

bcrypt hashes at most 72 bytes. Version 5 raises beyond that instead of truncating, and
nothing in the codebase caught it, so the limit surfaced as:

* an **unauthenticated 500** on `POST /v1/auth/login`, because `checkpw` raises inside
  the login path; and
* a **username-enumeration oracle**, because that call is only reached once the user row
  has been found (`user and user.is_active and verify_password(...)`), so an existing
  account answered 500 while an unknown one answered `AUTH_INVALID_CREDENTIALS`.

The limit is bytes, not characters, and this is a Persian-language deployment: 36
Persian characters is already 72 bytes, so a character-count check would pass passwords
that bcrypt then refuses. The tests below pin the byte boundary in both scripts and hold
the login response identical regardless of whether the account exists.
"""

from __future__ import annotations

import bcrypt
import pytest
from fastapi.testclient import TestClient

from src.domain.password_policy import (
    password_byte_length,
    validate_password_policy,
)

_LIMIT = 72
# The strict policy also requires upper, lower, digit and symbol, so the padding cannot
# be one repeated character; the `Aa1!` prefix keeps every byte-limit case admissible.
_PREFIX = "Aa1!"
_ASCII_AT_LIMIT = _PREFIX + "a" * (_LIMIT - len(_PREFIX))
_ASCII_OVER = _ASCII_AT_LIMIT + "a"
# Persian characters are two bytes each in UTF-8, so this is where a character-based
# check and a byte-based one disagree.
_PERSIAN_AT_LIMIT = _PREFIX + "\u0633" * ((_LIMIT - len(_PREFIX)) // 2)
_PERSIAN_OVER = _PREFIX + "\u0633" * (((_LIMIT - len(_PREFIX)) // 2) + 1)


def test_the_test_constants_are_the_boundary_they_claim_to_be() -> None:
    assert password_byte_length(_ASCII_AT_LIMIT) == _LIMIT
    assert password_byte_length(_ASCII_OVER) == _LIMIT + 1
    assert password_byte_length(_PERSIAN_AT_LIMIT) == _LIMIT
    assert password_byte_length(_PERSIAN_OVER) > _LIMIT
    # The point of the Persian case: it is well under 72 *characters*.
    assert len(_PERSIAN_OVER) < _LIMIT


def test_a_password_at_the_byte_limit_is_accepted() -> None:
    # Must not overshoot into rejecting usable passwords.
    validate_password_policy(_ASCII_AT_LIMIT, strict=True)
    validate_password_policy(_PERSIAN_AT_LIMIT, strict=True)


def test_a_password_one_byte_over_the_limit_is_rejected() -> None:
    with pytest.raises(ValueError, match="at most 72 bytes"):
        validate_password_policy(_ASCII_OVER, strict=True)


def test_the_limit_counts_bytes_not_characters() -> None:
    """The Persian over-limit fixture is refused for its byte count, not its characters.

    This is the case a `len(value) > 72` check would miss, and the one that matters for
    any password in a non-Latin script.
    """

    # Both assertions are the claim: it is under the limit by characters and over it by
    # bytes, so only a byte-based check refuses it.
    assert len(_PERSIAN_OVER) < _LIMIT
    assert password_byte_length(_PERSIAN_OVER) > _LIMIT
    with pytest.raises(ValueError, match="at most 72 bytes"):
        validate_password_policy(_PERSIAN_OVER, strict=True)


def test_the_message_names_characters_and_bytes_so_the_typing_can_be_counted() -> None:
    """A byte count alone reads as wrong to someone who typed fewer than 72 characters.

    Naming both counts shows which one ran out, which is what makes the message
    actionable rather than something to work around.
    """

    with pytest.raises(ValueError) as excinfo:
        validate_password_policy(_PERSIAN_OVER, strict=True)

    message = str(excinfo.value)
    # Derived, not hardcoded: the fixture is defined by the limit, so a hardcoded count
    # silently becomes a lie the moment the fixture changes.
    assert f"{len(_PERSIAN_OVER)} characters" in message
    assert f"{password_byte_length(_PERSIAN_OVER)} bytes" in message
    assert "more than one byte" in message
    # Both counts must differ, or the message would not show which limit was hit.
    assert len(_PERSIAN_OVER) != password_byte_length(_PERSIAN_OVER)


def test_an_ascii_password_is_not_told_about_multi_byte_characters() -> None:
    """The note is conditional, so it does not confuse the common case."""

    with pytest.raises(ValueError) as excinfo:
        validate_password_policy(_ASCII_OVER, strict=True)

    message = str(excinfo.value)
    assert "73 characters and 73 bytes" in message
    assert "more than one byte" not in message


def test_the_limit_is_enforced_even_when_the_strict_policy_is_off(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A relaxed install must still not accept a password it cannot hash.

    This is not a policy preference: `hashpw` raises beyond 72 bytes whatever the
    environment says, so skipping the check here only moves the failure deeper, to a 500
    inside the hash call.
    """

    monkeypatch.setenv("OKR_ENV", "development")
    monkeypatch.delenv("OKR_ENFORCE_STRONG_PASSWORD_POLICY", raising=False)

    # The relaxed path still accepts a weak, short password...
    validate_password_policy("weakpass")
    # ...but not one bcrypt cannot take.
    with pytest.raises(ValueError, match="at most 72 bytes"):
        validate_password_policy(_ASCII_OVER)


def test_verifying_an_over_long_password_returns_false_instead_of_raising() -> None:
    """The specific call whose exception became the unauthenticated 500."""

    from src.crud import verify_password

    stored = bcrypt.hashpw(b"short-password", bcrypt.gensalt()).decode()

    assert verify_password(_ASCII_OVER, stored) is False
    assert verify_password(_PERSIAN_OVER, stored) is False


def test_hashing_an_over_long_password_raises_the_policy_message() -> None:
    """bcrypt's own error is technical and names a truncation nobody should perform."""

    from src.crud import hash_password

    with pytest.raises(ValueError, match="at most 72 bytes"):
        hash_password(_ASCII_OVER)


def _client(monkeypatch: pytest.MonkeyPatch) -> TestClient:
    import backend_app.main as backend_main

    monkeypatch.setenv("OKR_ENV", "development")
    monkeypatch.setenv("OKR_BACKEND_ENFORCE_TOKEN", "false")
    monkeypatch.setenv("OKR_BACKEND_ENFORCE_REQUEST_SIGNING", "false")
    monkeypatch.setattr(backend_main, "init_database", lambda: None)
    monkeypatch.setitem(
        backend_main.app.dependency_overrides,
        backend_main.require_service_access,
        lambda: None,
    )
    return TestClient(backend_main.app, raise_server_exceptions=False)


def _login(client: TestClient, username: str, password: str):
    return client.post(
        "/v1/auth/login", json={"username": username, "password": password}
    )


def test_login_with_an_over_long_password_is_not_a_server_error(
    isolated_db, monkeypatch: pytest.MonkeyPatch
) -> None:
    from src.crud import create_user

    create_user("login-oversize", "StrongPass123!", role="admin")
    client = _client(monkeypatch)

    response = _login(client, "login-oversize", _ASCII_OVER)

    assert response.status_code == 200, response.text
    assert response.json()["success"] is False
    assert response.json()["error_code"] == "AUTH_INVALID_CREDENTIALS"


def test_login_does_not_reveal_whether_a_username_exists(
    isolated_db, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The enumeration oracle: existing and unknown accounts must answer identically.

    Before the fix the existing account raised out of `checkpw` and the unknown one did
    not, so the status code alone answered "does this username exist?".
    """

    from src.crud import create_user

    create_user("login-exists", "StrongPass123!", role="admin")
    client = _client(monkeypatch)

    existing = _login(client, "login-exists", _ASCII_OVER)
    unknown = _login(client, "login-does-not-exist", _ASCII_OVER)

    assert existing.status_code == unknown.status_code, (
        "an over-long password must not distinguish an existing account from an "
        f"unknown one ({existing.status_code} vs {unknown.status_code})"
    )
    assert existing.json()["error_code"] == unknown.json()["error_code"]
    assert existing.json()["success"] is unknown.json()["success"] is False


def test_a_password_at_the_byte_limit_can_be_set_and_used(
    isolated_db, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The cap must not quietly forbid the longest password it advertises."""

    from src.crud import authenticate_user_detailed, create_user

    create_user("login-at-limit", _ASCII_AT_LIMIT, role="admin")

    assert (
        authenticate_user_detailed("login-at-limit", _ASCII_AT_LIMIT)["success"] is True
    )


def test_a_persian_password_at_the_byte_limit_can_be_set_and_used(
    isolated_db, monkeypatch: pytest.MonkeyPatch
) -> None:
    from src.crud import authenticate_user_detailed, create_user

    create_user("login-persian-limit", _PERSIAN_AT_LIMIT, role="admin")

    result = authenticate_user_detailed("login-persian-limit", _PERSIAN_AT_LIMIT)

    assert result["success"] is True
