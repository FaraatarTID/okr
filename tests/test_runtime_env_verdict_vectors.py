"""Both languages answer the same question from one table.

The rule lives in ``src/domain/password_policy.py`` and in ``spa-bff/src/config.ts``.
They already drifted once - precedence, and a ``NODE_ENV === "development"`` shortcut -
so the vectors are shared rather than restated. Changing the rule in one language alone
fails the other suite.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from src.domain.password_policy import is_production_runtime

VECTORS_PATH = Path(__file__).parent / "fixtures" / "runtime_env_verdicts.json"
_VECTORS = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))
ENV_NAMES = tuple(_VECTORS["env_names"])


def _case_env(case: dict, name: str) -> str | None:
    """Map the JSON key (`okr_env`) back to the environment variable name."""

    return case.get(name.lower())


@pytest.mark.parametrize(
    "case",
    _VECTORS["cases"],
    ids=[case["name"] for case in _VECTORS["cases"]],
)
def test_the_verdict_matches_the_shared_vector(monkeypatch, case):
    for name in ENV_NAMES:
        value = _case_env(case, name)
        if value is None:
            monkeypatch.delenv(name, raising=False)
        else:
            monkeypatch.setenv(name, value)

    expected = case["verdict"]
    assert is_production_runtime() is (expected == "production"), case.get("note", "")
