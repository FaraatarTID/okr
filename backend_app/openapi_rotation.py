"""Document the password-rotation refusal on every route the gate protects.

``require_service_access`` refuses a flagged account with ``403`` and the code
``PASSWORD_CHANGE_REQUIRED`` on every protected route except the two that exist to
explain the flag and to clear it. FastAPI cannot infer a response raised by a
dependency, so the contract has to state it: without this the code is only discoverable
by reading the dependency, and a generated client has no way to model it.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from fastapi import FastAPI
from fastapi.routing import APIRoute

from backend_app.scope_resolution import (
    ROTATION_REQUIRED_CODE,
    password_rotation_allowed_for_path,
)
from backend_app.security import ROTATION_GATE_MARKER

ROTATION_ERROR_SCHEMA = "RotationRequiredError"

ROTATION_ERROR_DESCRIPTION = (
    "The account has a pending password rotation: protected routes answer 403 with the "
    f"code {ROTATION_REQUIRED_CODE} until /v1/auth/change-password succeeds. "
    "/v1/auth/me stays readable so a client can discover the flag."
)


def _iter_api_routes(routes: Iterable[Any]) -> Iterable[APIRoute]:
    """Yield the declared routes, descending through FastAPI's lazily included routers."""
    for route in routes:
        if isinstance(route, APIRoute):
            yield route
            continue
        original_router = getattr(route, "original_router", None)
        if original_router is not None:
            yield from _iter_api_routes(getattr(original_router, "routes", ()))


def _binds_rotation_gate(route: APIRoute) -> bool:
    pending = [route.dependant]
    while pending:
        dependant = pending.pop()
        if getattr(getattr(dependant, "call", None), ROTATION_GATE_MARKER, False):
            return True
        pending.extend(getattr(dependant, "dependencies", ()))
    return False


def all_operations(app: FastAPI) -> set[tuple[str, str]]:
    """Every declared ``(METHOD, path)`` pair, including the ones the gate does not guard."""
    operations: set[tuple[str, str]] = set()
    for route in _iter_api_routes(app.routes):
        for method in route.methods or ():
            if method in {"HEAD", "OPTIONS"}:
                continue
            operations.add((method, route.path))
    return operations


def password_gated_operations(app: FastAPI) -> set[tuple[str, str]]:
    """``(METHOD, path)`` pairs the rotation gate guards, exemptions excluded."""
    operations: set[tuple[str, str]] = set()
    for route in _iter_api_routes(app.routes):
        if password_rotation_allowed_for_path(route.path):
            continue
        if not _binds_rotation_gate(route):
            continue
        for method in route.methods or ():
            if method in {"HEAD", "OPTIONS"}:
                continue
            operations.add((method, route.path))
    return operations


def _rotation_response() -> dict[str, Any]:
    return {
        "description": ROTATION_ERROR_DESCRIPTION,
        "content": {
            "application/json": {
                "schema": {"$ref": f"#/components/schemas/{ROTATION_ERROR_SCHEMA}"}
            }
        },
    }


def _rotation_error_schema() -> dict[str, Any]:
    return {
        "title": ROTATION_ERROR_SCHEMA,
        "type": "object",
        "properties": {
            "detail": {
                "type": "string",
                "enum": [ROTATION_REQUIRED_CODE],
                "description": "Stable code the client must treat as 'rotate first'.",
            }
        },
        "required": ["detail"],
    }


def install_rotation_error_documentation(app: FastAPI) -> None:
    """Add the rotation 403, and its schema, to every gated operation in the schema."""
    build_schema = app.openapi

    def documented_openapi() -> dict[str, Any]:
        schema = build_schema()
        components = schema.setdefault("components", {}).setdefault("schemas", {})
        components[ROTATION_ERROR_SCHEMA] = _rotation_error_schema()
        paths = schema.get("paths", {})
        for method, path in sorted(password_gated_operations(app)):
            operation = paths.get(path, {}).get(method.lower())
            if not isinstance(operation, dict):
                continue
            operation.setdefault("responses", {})["403"] = _rotation_response()
        return schema

    app.openapi = documented_openapi  # type: ignore[method-assign]
