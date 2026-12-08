from __future__ import annotations

import importlib

import pytest

from src import crud_core_helpers
from src import crud_runtime_helpers


def test_runtime_update_fields_wrapper_contract_is_current(monkeypatch):
    captured = {}

    def fake_validate_update_fields_from_crud(
        *, entity_name, updates, allowed_fields, **_ignored
    ):
        captured.update(
            {
                "entity_name": entity_name,
                "updates": updates,
                "allowed_fields": allowed_fields,
            }
        )
        return None

    monkeypatch.setattr(
        crud_core_helpers,
        "validate_update_fields_from_crud",
        fake_validate_update_fields_from_crud,
    )

    crud_runtime_helpers._validate_update_fields(
        "goal", {"title": "v1"}, {"title", "description"}
    )

    assert captured == {
        "entity_name": "goal",
        "updates": {"title": "v1"},
        "allowed_fields": {"title", "description"},
    }


def test_the_auth_service_pass_through_layer_stays_deleted():
    """`src.domain.auth_service` only forwarded to `crud_auth_helpers`.

    35 of its 41 functions were a bare `return crud_auth_helpers.<same name>(...)`,
    so it added a layer without behaviour. Callers now reach the helpers directly.
    Reintroducing it would restore the indirection this replaced.
    """
    with pytest.raises(ModuleNotFoundError):
        importlib.import_module("src.domain.auth_service")


def test_runtime_helpers_delegate_to_auth_helpers_directly(monkeypatch):
    """The runtime wrappers must reach `crud_auth_helpers`, not a shim above it."""
    from src import crud_auth_helpers
    from tests._test_credentials import test_password

    secret = test_password("runtime_hash_password")
    captured = {}

    def fake_hash_password(*, password):
        captured["password"] = password
        return "hashed"

    monkeypatch.setattr(
        crud_auth_helpers, "hash_password_from_crud", fake_hash_password
    )

    assert crud_runtime_helpers.hash_password(secret) == "hashed"
    assert captured == {"password": secret}
