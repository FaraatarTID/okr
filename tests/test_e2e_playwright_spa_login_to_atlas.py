from __future__ import annotations

import importlib
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import time

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, TypedDict
from urllib.error import URLError
from urllib.request import urlopen

import pytest
from tests._test_credentials import credential_password


pytestmark = [pytest.mark.e2e, pytest.mark.integration]


_RUN_E2E_ENV = "OKR_RUN_PLAYWRIGHT_SPA_E2E"
_AUTHENTICATED_SHELL_ROUTES = {
    "/",
    "/dashboard",
    "/admin",
    "/check-in",
    "/daily",
    "/weekly",
    "/timeline",
    "/ritual",
    "/retrobox",
}

_TEST_PASSWORD = "E2E-Atlas-Password-123"
_E2E_ROLES: dict[str, tuple[str, str]] = {
    "admin": ("e2e_admin", _TEST_PASSWORD),
    "manager": ("e2e_manager", _TEST_PASSWORD),
    "member": ("e2e_member", _TEST_PASSWORD),
}
_PASSWORD_CHANGE_USERNAME = "e2e_password_change"
_PASSWORD_CHANGE_INITIAL_PASSWORD = (
    f"Aa1!{credential_password('e2e_password_change_initial')}"
)


class _JobResponse(TypedDict):
    status: int
    status_text: str
    url: str


_NEXT_TYPEGEN_FILES = ("next-env.d.ts", "tsconfig.json")


def _session_read_identity(source_path: str | None, status: int) -> str:
    if source_path == "/login" and status == 401:
        return "session.me.login_probe"
    if source_path in _AUTHENTICATED_SHELL_ROUTES and status == 200:
        return "session.me"
    return "session.me.unexpected"


def _capture_next_typegen_files(spa_root: Path) -> dict[str, bytes | None]:
    return {
        name: (spa_root / name).read_bytes() if (spa_root / name).is_file() else None
        for name in _NEXT_TYPEGEN_FILES
    }


def _expected_next_env_after_typegen(original: bytes, port: int) -> bytes | None:
    expected = original
    for type_file in (b"routes.d.ts", b"root-params.d.ts"):
        default_ref = b"./.next/dev/types/" + type_file
        e2e_ref = f"./.next/e2e-{port}/dev/types/".encode() + type_file
        if expected.count(default_ref) != 1:
            return None
        expected = expected.replace(default_ref, e2e_ref, 1)
    return expected


def _expected_tsconfig_after_typegen(original: bytes, port: int) -> bytes | None:
    pattern = re.compile(rb'(?m)^([\t ]*)"\.next/dev/types/\*\*/\*\.ts"(,?)(\r?\n)')
    matches = list(pattern.finditer(original))
    if len(matches) != 1:
        return None

    match = matches[0]
    indent, comma, newline = match.groups()
    separator = comma or b","
    e2e_root = f".next/e2e-{port}".encode()
    replacement = b"".join(
        (
            indent,
            b'".next/dev/types/**/*.ts"',
            separator,
            newline,
            indent,
            b'"',
            e2e_root,
            b'/types/**/*.ts",',
            newline,
            indent,
            b'"',
            e2e_root,
            b'/dev/types/**/*.ts"',
            newline,
        )
    )
    return original[: match.start()] + replacement + original[match.end() :]


def _normalize_typegen_line_endings(contents: bytes) -> bytes:
    """Next may rewrite generated type references with CRLF on Windows."""
    return contents.replace(b"\r\n", b"\n")


def _restore_next_typegen_files(
    spa_root: Path, port: int, snapshot: dict[str, bytes | None]
) -> set[str]:
    expected_generations = {
        "next-env.d.ts": _expected_next_env_after_typegen(
            snapshot.get("next-env.d.ts") or b"", port
        ),
        "tsconfig.json": _expected_tsconfig_after_typegen(
            snapshot.get("tsconfig.json") or b"", port
        ),
    }
    restored: set[str] = set()
    for name, original in snapshot.items():
        if original is None:
            continue
        path = spa_root / name
        if not path.is_file():
            continue
        generated = expected_generations.get(name)
        if generated is None or _normalize_typegen_line_endings(
            path.read_bytes()
        ) != _normalize_typegen_line_endings(generated):
            continue
        path.write_bytes(original)
        restored.add(name)
    return restored


def test_session_read_classification_only_exempts_known_login_401() -> None:
    assert _session_read_identity("/login", 401) == "session.me.login_probe"
    assert _session_read_identity("/", 200) == "session.me"
    assert _session_read_identity("/login", 200) == "session.me.unexpected"
    assert _session_read_identity("/", 401) == "session.me.unexpected"
    assert _session_read_identity("/admin", 503) == "session.me.unexpected"


def test_next_typegen_cleanup_restores_only_exact_run_generated_refs(
    tmp_path: Path,
) -> None:
    spa_root = tmp_path / "spa-web"
    spa_root.mkdir()
    next_env = spa_root / "next-env.d.ts"
    tsconfig = spa_root / "tsconfig.json"
    original_next_env = (
        b'/// <reference types="next" />\n'
        b'import "./.next/dev/types/routes.d.ts";\n'
        b'import "./.next/dev/types/root-params.d.ts";\n'
    )
    original_tsconfig = (
        b'{\n  "include": [\n'
        b'    ".next/types/**/*.ts",\n'
        b'    ".next/dev/types/**/*.ts"\n'
        b"  ]\n}\n"
    )
    next_env.write_bytes(original_next_env)
    tsconfig.write_bytes(original_tsconfig)
    snapshot = _capture_next_typegen_files(spa_root)

    next_env.write_bytes(
        original_next_env.replace(
            b"./.next/dev/types/", b"./.next/e2e-54321/dev/types/"
        ).replace(b"\n", b"\r\n")
    )
    tsconfig.write_bytes(
        original_tsconfig.replace(
            b'    ".next/dev/types/**/*.ts"\n',
            b'    ".next/dev/types/**/*.ts",\n'
            b'    ".next/e2e-54321/types/**/*.ts",\n'
            b'    ".next/e2e-54321/dev/types/**/*.ts"\n',
        ).replace(b"\n", b"\r\n")
    )

    restored = _restore_next_typegen_files(spa_root, 54321, snapshot)

    assert restored == {"next-env.d.ts", "tsconfig.json"}
    assert next_env.read_bytes() == original_next_env
    assert tsconfig.read_bytes() == original_tsconfig


def test_next_typegen_cleanup_preserves_unrelated_changes(tmp_path: Path) -> None:
    spa_root = tmp_path / "spa-web"
    spa_root.mkdir()
    next_env = spa_root / "next-env.d.ts"
    tsconfig = spa_root / "tsconfig.json"
    original_next_env = b'import "./.next/dev/types/routes.d.ts";\n'
    original_tsconfig = b'{\n  "include": [\n    ".next/dev/types/**/*.ts"\n  ]\n}\n'
    next_env.write_bytes(original_next_env)
    tsconfig.write_bytes(original_tsconfig)
    snapshot = _capture_next_typegen_files(spa_root)

    next_env.write_bytes(
        original_next_env.replace(
            b"./.next/dev/types/", b"./.next/e2e-54321/dev/types/"
        )
        + b"// unrelated edit\n"
    )
    tsconfig.write_bytes(
        original_tsconfig.replace(
            b'    ".next/dev/types/**/*.ts"\n',
            b'    ".next/dev/types/**/*.ts",\n'
            b'    ".next/e2e-54321/types/**/*.ts",\n'
            b'    ".next/e2e-54321/dev/types/**/*.ts"\n',
        )
    )

    restored = _restore_next_typegen_files(spa_root, 54321, snapshot)

    assert restored == {"tsconfig.json"}
    assert next_env.read_bytes().endswith(b"// unrelated edit\n")
    assert tsconfig.read_bytes() == original_tsconfig


def _truthy(raw: str | None) -> bool:
    return str(raw or "").strip().lower() in {"1", "true", "yes", "on"}


def _free_local_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _env_float(name: str, default: float) -> float:
    raw = str(os.getenv(name, "")).strip()
    if not raw:
        return default
    try:
        value = float(raw)
    except ValueError:
        return default
    return float(value) if value > 0 else default


def test_resolves_playwright_managed_chromium_without_explicit_or_system_browser(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    from types import ModuleType, SimpleNamespace

    browser_path = tmp_path / "playwright-chromium"
    browser_path.write_bytes(b"browser")

    class _PlaywrightManager:
        def __enter__(self) -> SimpleNamespace:
            return SimpleNamespace(
                chromium=SimpleNamespace(executable_path=str(browser_path))
            )

        def __exit__(self, *_args: object) -> None:
            return None

    manager = _PlaywrightManager()
    playwright_package = ModuleType("playwright")
    playwright_package.__path__ = []  # type: ignore[attr-defined]
    sync_api = ModuleType("playwright.sync_api")
    sync_api.sync_playwright = lambda: manager  # type: ignore[attr-defined]
    sync_api.Error = RuntimeError  # type: ignore[attr-defined]

    monkeypatch.delenv("PLAYWRIGHT_CHROMIUM_EXECUTABLE", raising=False)
    monkeypatch.setitem(sys.modules, "playwright", playwright_package)
    monkeypatch.setitem(sys.modules, "playwright.sync_api", sync_api)
    monkeypatch.setattr(Path, "is_file", lambda path: path == browser_path)

    assert _resolve_chromium_executable() == str(browser_path)


def test_opted_in_e2e_fails_when_chromium_is_missing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv(_RUN_E2E_ENV, "1")
    monkeypatch.setattr(
        sys.modules[__name__], "_resolve_chromium_executable", lambda: None
    )

    with pytest.raises(pytest.fail.Exception, match="Chromium"):
        _require_e2e_playwright_prereqs()


def test_opted_in_e2e_fails_when_npm_is_missing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv(_RUN_E2E_ENV, "1")
    monkeypatch.setattr("shutil.which", lambda _name: None)

    with pytest.raises(pytest.fail.Exception, match="npm"):
        _npm_command()


def test_opted_in_e2e_fails_when_playwright_cannot_launch_chromium(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from types import ModuleType

    class _LaunchError(Exception):
        pass

    class _Chromium:
        def launch(self, **_kwargs: object) -> None:
            raise _LaunchError("launch details must not be logged")

    sync_api = ModuleType("playwright.sync_api")
    sync_api.Error = _LaunchError  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "playwright.sync_api", sync_api)
    monkeypatch.setenv(_RUN_E2E_ENV, "1")

    with pytest.raises(pytest.fail.Exception, match="launch Chromium"):
        _launch_chromium(_Chromium(), {"headless": True})


def test_opted_in_e2e_fails_when_playwright_package_is_missing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv(_RUN_E2E_ENV, "1")

    def _missing_package(_module_name: str) -> object:
        raise ModuleNotFoundError("playwright package is missing")

    monkeypatch.setattr(importlib, "import_module", _missing_package)

    with pytest.raises(pytest.fail.Exception, match="Playwright is required"):
        _require_playwright_package()


def _resolve_chromium_executable() -> str | None:
    env_path = str(os.getenv("PLAYWRIGHT_CHROMIUM_EXECUTABLE") or "").strip()
    if env_path:
        if not Path(env_path).is_file():
            return None
        return env_path

    candidates = [
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    ]
    for candidate in candidates:
        if Path(candidate).is_file():
            return candidate

    try:
        from playwright.sync_api import Error, sync_playwright

        with sync_playwright() as playwright:
            managed_path = str(playwright.chromium.executable_path)
        if Path(managed_path).is_file():
            return managed_path
    except ImportError:
        return None
    except (Error, OSError, RuntimeError):
        pass
    return None


def _npm_command() -> list[str]:
    npm_name = "npm.cmd" if os.name == "nt" else "npm"
    npm_path = shutil.which(npm_name)
    if not npm_path:
        message = f"{npm_name} is required for SPA e2e but was not found on PATH."
        if _truthy(os.getenv(_RUN_E2E_ENV)):
            pytest.fail(message, pytrace=False)
        pytest.skip(message)
    assert npm_path is not None
    return [npm_path]


def _require_e2e_playwright_prereqs() -> None:
    chromium_path = _resolve_chromium_executable()
    if not chromium_path:
        message = (
            "Playwright SPA e2e requires a Chromium-compatible browser. "
            "Set PLAYWRIGHT_CHROMIUM_EXECUTABLE to a local Chrome/Edge binary, "
            "or install one via `python -m playwright install chromium`."
        )
        if _truthy(os.getenv(_RUN_E2E_ENV)):
            pytest.fail(message, pytrace=False)
        pytest.skip(message)


def _require_playwright_package() -> None:
    try:
        importlib.import_module("playwright.sync_api")
    except ModuleNotFoundError:
        pytest.fail(
            "Playwright is required for the opted-in SPA e2e run. "
            "Install dependencies and run `python -m playwright install chromium`.",
            pytrace=False,
        )


def _launch_chromium(chromium: Any, launch_kwargs: dict[str, object]) -> Any:
    from playwright.sync_api import Error

    try:
        return chromium.launch(**launch_kwargs)
    except Error:
        pytest.fail(
            "Playwright could not launch Chromium for the opted-in E2E run.",
            pytrace=False,
        )


def _wait_for_http(url: str, *, timeout_seconds: float) -> bool:
    deadline = time.time() + float(timeout_seconds)
    while time.time() < deadline:
        try:
            with urlopen(url, timeout=1.5) as response:  # nosec B310
                status = int(getattr(response, "status", 0) or 0)
                if 200 <= status < 500:
                    return True
        except (URLError, OSError):
            pass
        time.sleep(0.5)
    return False


def _wait_for_http_and_process(
    url: str,
    process: subprocess.Popen[Any] | None,
    *,
    timeout_seconds: float,
) -> tuple[bool, int | None]:
    deadline = time.time() + float(timeout_seconds)
    while time.time() < deadline:
        if process is not None and process.poll() is not None:
            return False, process.returncode
        try:
            with urlopen(url, timeout=1.5) as response:  # nosec B310
                status = int(getattr(response, "status", 0) or 0)
                if 200 <= status < 500:
                    return True, None
        except (URLError, OSError):
            pass
        time.sleep(0.5)
    return False, process.returncode if process is not None else None


def _terminate_process(process: subprocess.Popen[Any] | None) -> None:
    if process is None or process.poll() is not None:
        return
    if os.name == "nt":
        # npm.cmd is a wrapper; terminating only its Popen handle can leave the
        # Next.js node child alive and lock the next serial E2E run.
        subprocess.run(
            ["taskkill", "/PID", str(process.pid), "/T", "/F"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        )
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=5)
        return
    process.terminate()
    try:
        process.wait(timeout=12)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait(timeout=5)


def _read_log_tail(path: Path, *, max_chars: int = 4000) -> str:
    if not path.exists():
        return ""
    text = path.read_text(encoding="utf-8", errors="replace")
    return text[-max_chars:]


def _seed_database(repo_root: Path, env: dict[str, str]) -> None:
    script = """
import os
from datetime import datetime, timedelta, timezone

from sqlmodel import Session

import src.crud as crud
import src.database as database
from src.models import (
    AlignmentEdge,
    Cycle,
    ExperimentDecision,
    Goal,
    KeyResult,
    LifecycleState,
    Objective,
    Task,
    TaskStatus,
    User,
    UserRole,
    WorkLog,
)

database.DATABASE_URL = None
database._engine = None
database._migrations_applied_urls.clear()
database.init_database()
engine = database.get_engine()

now = datetime.now(timezone.utc).replace(tzinfo=None)
start = now - timedelta(days=14)
end = now + timedelta(days=30)

with Session(engine, expire_on_commit=False) as session:
    admin_user = User(
        username='e2e_admin',
        password_hash=crud.hash_password('E2E-Atlas-Password-123'),
        display_name='E2E Admin',
        role=UserRole.ADMIN,
        is_active=True,
        must_change_password=False,
        password_changed_at=now,
    )
    manager_user = User(
        username='e2e_manager',
        password_hash=crud.hash_password('E2E-Atlas-Password-123'),
        display_name='E2E Manager',
        role=UserRole.MANAGER,
        is_active=True,
        must_change_password=False,
        password_changed_at=now,
    )
    member_user = User(
        username='e2e_member',
        password_hash=crud.hash_password('E2E-Atlas-Password-123'),
        display_name='E2E Member',
        role=UserRole.MEMBER,
        is_active=True,
        must_change_password=False,
        password_changed_at=now,
    )
    password_change_user = User(
        username='e2e_password_change',
        password_hash=crud.hash_password(os.environ['OKR_E2E_PASSWORD_CHANGE_INITIAL_PASSWORD']),
        display_name='E2E Password Change',
        role=UserRole.MEMBER,
        is_active=True,
        must_change_password=False,
        password_changed_at=now,
    )
    session.add(admin_user)
    session.add(manager_user)
    session.flush()
    member_user.manager_id = manager_user.id
    session.add(member_user)
    session.add(password_change_user)
    session.flush()

    e2e_cycle = Cycle(
        title='E2E Core Cycle',
        start_date=start,
        end_date=end,
        is_active=True,
        owner_manager_id=None,
    )
    session.add(e2e_cycle)
    session.flush()

    admin_goal = Goal(
        owner_id=admin_user.id,
        cycle_id=e2e_cycle.id,
        title='E2E Admin Goal',
        progress=25,
        created_by='e2e_admin',
    )
    manager_goal = Goal(
        owner_id=manager_user.id,
        cycle_id=e2e_cycle.id,
        title='E2E Manager Goal',
        progress=20,
        created_by='e2e_manager',
    )
    member_goal = Goal(
        owner_id=member_user.id,
        cycle_id=e2e_cycle.id,
        title='E2E Member Goal',
        progress=15,
        created_by='e2e_member',
    )
    session.add(admin_goal)
    session.add(manager_goal)
    session.add(member_goal)
    session.flush()

    admin_objective = Objective(
        goal_id=admin_goal.id,
        title='E2E Admin Objective',
        progress=20,
        created_by='e2e_admin',
    )
    manager_objective = Objective(
        goal_id=manager_goal.id,
        title='E2E Manager Objective',
        progress=18,
        created_by='e2e_manager',
    )
    member_objective = Objective(
        goal_id=member_goal.id,
        title='E2E Member Objective',
        progress=16,
        created_by='e2e_member',
    )
    session.add(admin_objective)
    session.add(manager_objective)
    session.add(member_objective)
    session.flush()

    admin_kr = KeyResult(
        objective_id=admin_objective.id,
        title='E2E Admin Key Result',
        progress=10,
        target_value=100.0,
        current_value=10.0,
        state=LifecycleState.ACTIVE,
        created_by='e2e_admin',
    )
    manager_kr = KeyResult(
        objective_id=manager_objective.id,
        title='E2E Manager Key Result',
        progress=14,
        target_value=50.0,
        current_value=10.0,
        state=LifecycleState.ACTIVE,
        created_by='e2e_manager',
    )
    member_kr = KeyResult(
        objective_id=member_objective.id,
        title='E2E Member Key Result',
        progress=16,
        target_value=20.0,
        current_value=5.0,
        state=LifecycleState.ACTIVE,
        created_by='e2e_member',
    )
    session.add(admin_kr)
    session.add(manager_kr)
    session.add(member_kr)
    session.flush()

    admin_task = Task(
        key_result_id=admin_kr.id,
        title='E2E Admin Focus Task',
        progress=0,
        status=TaskStatus.TODO,
        assignee_id=admin_user.id,
        created_by='e2e_admin',
    )
    manager_task = Task(
        key_result_id=manager_kr.id,
        title='E2E Manager Focus Task',
        progress=0,
        status=TaskStatus.TODO,
        assignee_id=manager_user.id,
        created_by='e2e_manager',
    )
    member_task = Task(
        key_result_id=member_kr.id,
        title='E2E Member Focus Task',
        progress=0,
        status=TaskStatus.TODO,
        assignee_id=member_user.id,
        created_by='e2e_member',
    )
    session.add(admin_task)
    session.add(manager_task)
    session.add(member_task)
    session.flush()
    session.add(
        AlignmentEdge(
            parent_id=manager_objective.id,
            child_id=admin_objective.id,
            created_by='e2e_admin',
        )
    )
    session.add(
        WorkLog(
            task_id=admin_task.id,
            start_time=now - timedelta(minutes=30),
            end_time=now - timedelta(minutes=5),
            duration_minutes=25,
            summary='\\u062c\\u0644\\u0633\\u0647\\u0654 \\u062a\\u0645\\u0631\\u06a9\\u0632 \\u0628\\u0631\\u0627\\u06cc \\u0647\\u062f\\u0641 \\u062a\\u06cc\\u0645',
            decision=ExperimentDecision.UNKNOWN,
        )
    )
    session.commit()
"""
    result = subprocess.run(
        [sys.executable, "-c", script],
        cwd=repo_root,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        raise RuntimeError(
            f"Database seed failed.\\nstdout:\\n{result.stdout}\\nstderr:\\n{result.stderr}"
        )


@dataclass(frozen=True)
class E2EStack:
    app_url: str
    backend_log_path: Path


@pytest.fixture(scope="module")
def e2e_stack(
    tmp_path_factory: pytest.TempPathFactory,
) -> Any:
    if not _truthy(os.getenv(_RUN_E2E_ENV)):
        pytest.skip(
            f"Playwright SPA e2e is disabled. Set {_RUN_E2E_ENV}=1 to run this test."
        )

    _require_playwright_package()
    _require_e2e_playwright_prereqs()

    repo_root = Path(__file__).resolve().parents[1]
    tmp_dir = tmp_path_factory.mktemp("playwright_spa_e2e")
    db_path = tmp_dir / "playwright_spa_e2e.sqlite3"
    db_url = f"sqlite:///{db_path.as_posix()}"
    backend_port = _free_local_port()
    bff_port = _free_local_port()
    app_port = _free_local_port()
    service_token = "e2e-service-token"
    signing_secret = "e2e-only-shared-request-signing-secret-2026"
    signing_key_id = "e2e-fixture-key"

    env = os.environ.copy()
    existing_pythonpath = str(env.get("PYTHONPATH", "")).strip()
    pythonpath_parts = [str(repo_root)]
    if existing_pythonpath:
        pythonpath_parts.append(existing_pythonpath)
    env["PYTHONPATH"] = os.pathsep.join(pythonpath_parts)
    env.update(
        {
            "OKR_DATABASE_URL": db_url,
            "DATABASE_URL": db_url,
            "OKR_ALLOW_NON_SUPABASE_DB": "true",
            "OKR_ENV": "development",
            "ALLOW_EXTERNAL_AI": "false",
            "OKR_BACKEND_API_URL": f"http://127.0.0.1:{backend_port}",
            "OKR_BACKEND_HOST": "127.0.0.1",
            "OKR_BACKEND_PORT": str(backend_port),
            "OKR_BACKEND_SERVICE_TOKEN": service_token,
            "OKR_BACKEND_ENFORCE_TOKEN": "true",
            "OKR_BACKEND_ENFORCE_REQUEST_SIGNING": "true",
            "OKR_BACKEND_SIGNING_SECRET": signing_secret,
            "OKR_BACKEND_SIGNING_KEY_ID": signing_key_id,
            "OKR_BACKEND_SECURITY_STATE_BACKEND": "database",
            # This packet exercises role-route behavior, not rate limiting. All
            # simulated users share the fixture's trusted loopback client IP.
            "OKR_BACKEND_RATE_LIMIT_MAX_REQUESTS": "10000",
            "OKR_ALEMBIC_UPGRADE_TARGET": "heads",
            "OKR_WORKER_HEARTBEAT_PATH": str(tmp_dir / "worker-heartbeat"),
            "PYTHONUNBUFFERED": "1",
        }
    )

    seed_env = env.copy()
    seed_env["OKR_E2E_PASSWORD_CHANGE_INITIAL_PASSWORD"] = (
        _PASSWORD_CHANGE_INITIAL_PASSWORD
    )
    _seed_database(repo_root, seed_env)

    backend_log_path = tmp_dir / "backend.log"
    bff_log_path = tmp_dir / "bff.log"
    spa_log_path = tmp_dir / "spa.log"
    worker_log_path = tmp_dir / "worker.log"

    backend_process: subprocess.Popen[Any] | None = None
    bff_process: subprocess.Popen[Any] | None = None
    spa_process: subprocess.Popen[Any] | None = None
    worker_process: subprocess.Popen[Any] | None = None
    spa_typegen_snapshot: dict[str, bytes | None] | None = None

    with (
        backend_log_path.open("w", encoding="utf-8") as backend_log,
        bff_log_path.open("w", encoding="utf-8") as bff_log,
        spa_log_path.open("w", encoding="utf-8") as spa_log,
        worker_log_path.open("w", encoding="utf-8") as worker_log,
    ):
        try:
            startup_timeout_backend = _env_float(
                "OKR_E2E_BACKEND_STARTUP_TIMEOUT_SECONDS", 60.0
            )
            startup_timeout_bff = _env_float(
                "OKR_E2E_BFF_STARTUP_TIMEOUT_SECONDS", 90.0
            )
            startup_timeout_spa = _env_float(
                "OKR_E2E_SPA_STARTUP_TIMEOUT_SECONDS", 180.0
            )

            backend_process = subprocess.Popen(
                [sys.executable, "-m", "backend_app.run_api"],
                cwd=repo_root,
                env=env,
                stdout=backend_log,
                stderr=subprocess.STDOUT,
            )
            backend_ready, backend_returncode = _wait_for_http_and_process(
                f"http://127.0.0.1:{backend_port}/healthz",
                process=backend_process,
                timeout_seconds=startup_timeout_backend,
            )
            if not backend_ready:
                _terminate_process(backend_process)
                if backend_returncode is not None:
                    raise RuntimeError(
                        "Backend API exited during startup.\\n"
                        f"backend returncode={backend_returncode}\\n"
                        f"backend.log tail:\\n{_read_log_tail(backend_log_path)}"
                    )
                raise RuntimeError(
                    "Backend API did not become healthy in time.\\n"
                    f"backend.log tail:\\n{_read_log_tail(backend_log_path)}"
                )

            worker_process = subprocess.Popen(
                [sys.executable, "-m", "backend_app.worker"],
                cwd=repo_root,
                env=env,
                stdout=worker_log,
                stderr=subprocess.STDOUT,
            )
            worker_ready, _ = _wait_for_http_and_process(
                f"http://127.0.0.1:{backend_port}/healthz",
                process=backend_process,
                timeout_seconds=5,
            )
            if not worker_ready:
                if worker_process.poll() is not None:
                    _terminate_process(worker_process)
                    raise RuntimeError(
                        "Backend worker exited during startup.\\n"
                        f"worker.log tail:\\n{_read_log_tail(worker_log_path)}"
                    )
                time.sleep(0.5)

            bff_env = env.copy()
            bff_env.update(
                {
                    "BFF_HOST": "127.0.0.1",
                    "BFF_PORT": str(bff_port),
                    "BFF_SESSION_SECRET": "e2e-session-secret-at-least-32-chars",
                    "BFF_SESSION_TTL_SECONDS": "28800",
                    "BFF_COOKIE_SECURE": "false",
                    "OKR_BACKEND_API_URL": f"http://127.0.0.1:{backend_port}",
                    "OKR_BACKEND_SERVICE_TOKEN": service_token,
                    "OKR_BACKEND_SIGNING_SECRET": signing_secret,
                    "OKR_BACKEND_SIGNING_KEY_ID": signing_key_id,
                    "BFF_REQUEST_TIMEOUT_MS": "20000",
                }
            )
            bff_process = subprocess.Popen(
                [*_npm_command(), "run", "dev"],
                cwd=repo_root / "spa-bff",
                env=bff_env,
                stdout=bff_log,
                stderr=subprocess.STDOUT,
            )
            if not _wait_for_http_and_process(
                f"http://127.0.0.1:{bff_port}/healthz",
                process=bff_process,
                timeout_seconds=startup_timeout_bff,
            ):
                _terminate_process(bff_process)
                raise RuntimeError(
                    "SPA BFF did not become healthy in time.\\n"
                    f"bff.log tail:\\n{_read_log_tail(bff_log_path)}"
                )

            spa_env = env.copy()
            spa_env.update(
                {
                    "BFF_PUBLIC_ORIGIN": f"http://127.0.0.1:{bff_port}",
                    "OKR_E2E_NEXT_DIST_DIR": f".next/e2e-{app_port}",
                }
            )
            spa_typegen_snapshot = _capture_next_typegen_files(repo_root / "spa-web")
            spa_process = subprocess.Popen(
                [
                    *_npm_command(),
                    "run",
                    "dev",
                    "--",
                    "--port",
                    str(app_port),
                    "--hostname",
                    "127.0.0.1",
                ],
                cwd=repo_root / "spa-web",
                env=spa_env,
                stdout=spa_log,
                stderr=subprocess.STDOUT,
            )
            if not _wait_for_http_and_process(
                f"http://127.0.0.1:{app_port}/login",
                process=spa_process,
                timeout_seconds=startup_timeout_spa,
            ):
                _terminate_process(spa_process)
                raise RuntimeError(
                    "SPA Web did not become healthy in time.\\n"
                    f"spa.log tail:\\n{_read_log_tail(spa_log_path)}"
                )

            yield E2EStack(
                app_url=f"http://127.0.0.1:{app_port}",
                backend_log_path=backend_log_path,
            )
        finally:
            _terminate_process(spa_process)
            _terminate_process(bff_process)
            _terminate_process(backend_process)
            _terminate_process(worker_process)
            if spa_typegen_snapshot is not None:
                _restore_next_typegen_files(
                    repo_root / "spa-web", app_port, spa_typegen_snapshot
                )


def _login(page, username: str, password: str) -> None:
    from playwright.sync_api import expect

    username_input = page.locator("#username")
    password_input = page.locator("#password")
    sign_in_button = page.get_by_role("button", name="Sign in", exact=True)
    observed_login_payload: dict[str, object] = {}

    def _capture_request(request) -> None:
        if request.url.endswith("/api/session/login") and request.method == "POST":
            try:
                observed_login_payload.update({"json": request.post_data_json})
            except Exception:
                observed_login_payload.update({"raw": request.post_data or ""})

    page.on("request", _capture_request)

    expect(username_input).to_be_visible(timeout=60_000)
    username_input.click()
    username_input.fill("")
    username_input.type(username, delay=10)
    expect(password_input).to_be_visible(timeout=60_000)
    password_input.click()
    password_input.fill("")
    password_input.type(password, delay=10)
    resolved_username = username_input.input_value()
    resolved_password = password_input.input_value()
    if resolved_username != username or resolved_password != password:
        page.evaluate(
            """
            ([user, pwd]) => {
              const usernameEl = document.querySelector("#username");
              const passwordEl = document.querySelector("#password");
              if (usernameEl) {
                usernameEl.value = String(user || "");
                usernameEl.dispatchEvent(new Event("input", { bubbles: true }));
              }
              if (passwordEl) {
                passwordEl.value = String(pwd || "");
                passwordEl.dispatchEvent(new Event("input", { bubbles: true }));
              }
            }
            """,
            [username, password],
        )
        page.wait_for_timeout(100)
        resolved_username = username_input.input_value()
        resolved_password = password_input.input_value()
        if resolved_username != username or resolved_password != password:
            raise AssertionError("Failed to populate login fields.")
    for _ in range(5):
        if sign_in_button.is_enabled():
            break
        page.wait_for_timeout(200)
    sign_in_button.click()
    if not observed_login_payload:
        raise AssertionError("Login request payload was not observed.")
    request_payload = observed_login_payload.get("json")
    if isinstance(request_payload, dict):
        assert str(request_payload.get("username", "")) == username, (
            f"Sent username mismatch: {request_payload.get('username')!r} != {username!r}"
        )
        if str(request_payload.get("password", "")) != password:
            raise AssertionError("Sent password mismatch.")
    expect(page.get_by_role("button", name="Sign out", exact=True)).to_be_visible(
        timeout=90_000
    )


def _run_timer_path(page) -> None:
    from playwright.sync_api import expect

    active_task_select = page.locator("#focus-task-ref")
    timer_start_events: list[dict[str, object]] = []
    timer_stop_events: list[dict[str, object]] = []

    def _capture_timer_response(response) -> None:
        url = str(response.url or "")
        if "/api/backend/v1/timer/start" in url:
            timer_start_events.append(
                {
                    "status": response.status,
                    "status_text": str(response.status_text),
                    "url": url,
                }
            )
        elif "/api/backend/v1/timer/stop" in url:
            timer_stop_events.append(
                {
                    "status": response.status,
                    "status_text": str(response.status_text),
                    "url": url,
                }
            )

    page.on("response", _capture_timer_response)

    expect(active_task_select).to_be_visible(timeout=90_000)
    page.wait_for_function(
        "() => (document.querySelectorAll('#focus-task-ref option') || []).length >= 1",
        timeout=90_000,
    )

    start_button = page.get_by_role("button", name="Start timer", exact=True)
    expect(start_button).to_be_visible(timeout=90_000)

    fallback_cycle_hinted = False
    valid_task_indices: list[int] = []
    option_count = 0
    for _ in range(240):
        option_count = active_task_select.locator("option").count()
        if option_count < 1:
            page.wait_for_timeout(250)
            continue
        valid_task_indices = []
        for option_index in range(option_count):
            option = active_task_select.locator("option").nth(option_index)
            option_value = option.get_attribute("value") or ""
            option_label = (option.text_content() or "").strip().lower()
            if option_value and option_label != "none":
                valid_task_indices.append(option_index)
        if valid_task_indices:
            break

        if option_count == 1 and not fallback_cycle_hinted:
            page.goto(
                f"{page.url.split('?')[0].rstrip('/')}/?cycle=1&sel=goal_1",
                wait_until="domcontentloaded",
                timeout=90_000,
            )
            fallback_cycle_hinted = True
            page.wait_for_timeout(1_000)
        else:
            page.wait_for_timeout(500)

    if option_count < 1:
        pytest.fail(
            "Active Initiative selector has no option elements after login; cannot start timer."
        )
    if not valid_task_indices:
        options_snapshot = []
        try:
            for option_index in range(option_count):
                option = active_task_select.locator("option").nth(option_index)
                value = option.get_attribute("value") or ""
                label = option.text_content() or ""
                options_snapshot.append(f"{option_index}:{value}:{label.strip()}")
        except Exception:
            options_snapshot = ["<unavailable>"]
        raise AssertionError(
            "Active Initiative selector has no initiative values; cannot start timer. "
            f"Options seen: {options_snapshot!r}"
        )

    active_task_select.select_option(index=valid_task_indices[0])
    expect(start_button).to_be_enabled(timeout=90_000)

    timer_started = False
    last_start_status = "not-started"
    timer_dialog = page.get_by_role("dialog", name="Focus timer session")
    timer_error_locator = page.locator("text=/timer/i")
    for option_index in valid_task_indices:
        active_task_select.select_option(index=option_index)
        page.wait_for_timeout(150)
        try:
            expect(start_button).to_be_enabled(timeout=1_000)
        except Exception:
            continue
        start_button.click()
        if timer_start_events:
            last_start_status = str(timer_start_events[-1].get("status", "no-status"))
        if last_start_status != "404":
            try:
                expect(timer_dialog).to_be_visible(timeout=1_500)
                timer_started = True
                break
            except Exception:
                pass
        page.wait_for_timeout(250)
        if timer_error_locator.count() > 0 and timer_error_locator.first.is_visible():
            page.keyboard.press("Escape")

    if not timer_started:
        start_options = []
        try:
            for option_index in range(option_count):
                option = active_task_select.locator("option").nth(option_index)
                value = option.get_attribute("value") or ""
                label = option.text_content() or ""
                start_options.append(f"{option_index}:{value}:{label}")
        except Exception:
            pass
        last_start = timer_start_events[-1] if timer_start_events else {}
        last_stop = timer_stop_events[-1] if timer_stop_events else {}
        last_timer_error_message = ""
        try:
            last_timer_error_message = timer_error_locator.first.text_content() or ""
        except Exception:
            last_timer_error_message = ""
        start_msg = str(last_start.get("status", "no-request"))
        stop_msg = str(last_stop.get("status", "no-request"))
        raise AssertionError(
            "Could not start timer for any visible task option. "
            f"Last timer start status={start_msg}, stop status={stop_msg}, "
            f"start message={last_start_status}, options={start_options}. "
            f"Last timer error text={last_timer_error_message!r}"
        )

    timer_dialog = page.get_by_role("dialog", name="Focus timer session")
    expect(timer_dialog).to_be_visible(timeout=90_000)
    timer_dialog.get_by_role("button", name="Close", exact=True).click()
    expect(timer_dialog).not_to_be_visible(timeout=90_000)


def _run_check_in_path(page, expected_kr_title: str) -> None:
    from playwright.sync_api import expect

    page.get_by_role("button", name="Check-In").click()
    expect(page.get_by_role("button", name="2. Check-Ins", exact=True)).to_be_visible(
        timeout=90_000
    )
    page.get_by_role("button", name="2. Check-Ins", exact=True).click()
    kr_card = page.locator(".checkin-kr-card").filter(has_text=expected_kr_title)
    expect(kr_card).to_have_count(1, timeout=90_000)
    expect(kr_card).to_be_visible(timeout=90_000)
    metric_input = kr_card.locator('input[placeholder^="e.g."]').first
    expect(metric_input).to_be_visible(timeout=90_000)
    metric_input.fill("11")
    submit_checkin = kr_card.get_by_role("button", name="Submit Check-In", exact=True)
    with page.expect_response(
        lambda response: "/api/backend/v1/check-ins" in response.url
        and response.request.method == "POST"
    ) as checkin_response:
        submit_checkin.click()
    assert checkin_response.value.ok, (
        "Seeded active key result check-in failed: "
        f"HTTP {checkin_response.value.status}"
    )
    expect(kr_card).to_have_count(0, timeout=90_000)
    expect(page.get_by_text("All clear for this cycle.", exact=True)).to_be_visible(
        timeout=90_000
    )


def _run_weekly_job_path(page) -> None:
    from playwright.sync_api import expect

    job_events: list[_JobResponse] = []

    def _capture_job_response(response) -> None:
        url = str(response.url or "")
        if "/api/backend/v1/jobs" in url:
            job_events.append(
                {
                    "status": response.status,
                    "status_text": str(response.status_text),
                    "url": url,
                }
            )

    page.get_by_role("button", name="Weekly Report").click()
    weekly_pdf = page.get_by_role("button", name="Export Weekly PDF")
    expect(weekly_pdf).to_be_visible(timeout=90_000)
    expect(weekly_pdf).to_be_enabled(timeout=90_000)

    page.on("response", _capture_job_response)
    weekly_pdf.click()
    try:
        expect(weekly_pdf).to_have_text("Exporting...", timeout=15_000)
    except Exception:
        try:
            expect(weekly_pdf).to_have_text(
                "PDF export unavailable; downloaded HTML fallback.", timeout=1_000
            )
        except Exception:
            pass

    page.wait_for_timeout(1_000)
    if not job_events:
        raise AssertionError(
            "No weekly job response observed after clicking Export Weekly PDF. "
            "If this mode does not use backend job API in current build, capture backend path explicitly."
        )
    last_event = job_events[-1]
    if last_event["status"] >= 400:
        raise AssertionError(
            f"Weekly export request failed with status={last_event.get('status')}, "
            f"url={last_event.get('url')}, status_text={last_event.get('status_text')}"
        )

    fallback_error = page.locator(
        "text=PDF export unavailable; downloaded HTML fallback."
    )
    if fallback_error.count() > 0:
        expect(fallback_error).to_be_visible(timeout=1_000)


def _run_admin_mutation_path(page) -> None:
    from playwright.sync_api import expect

    page.get_by_role("button", name="Admin").click()
    expect(page.get_by_role("heading", name="Platform Controls")).to_be_visible(
        timeout=90_000
    )
    page.get_by_role("button", name="Cycles").click()
    page.get_by_placeholder("Cycle title (example: Q1-2026)").fill(
        f"E2E Cycle {datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}"
    )

    date_inputs = page.locator("input[type='date']")
    expect(date_inputs).to_have_count(2, timeout=20_000)
    start_day = (datetime.now(timezone.utc) - timedelta(days=2)).strftime("%Y-%m-%d")
    end_day = (datetime.now(timezone.utc) + timedelta(days=6)).strftime("%Y-%m-%d")
    date_inputs.first.fill(start_day)
    date_inputs.nth(1).fill(end_day)

    owner_select = page.locator("select").filter(
        has_text="Select cycle owner (manager/admin)"
    )
    expect(owner_select).to_be_visible(timeout=20_000)
    owner_select.select_option(label="E2E Admin")
    page.get_by_role("button", name="Create cycle").click()
    expect(page.get_by_text("Cycle created.")).to_be_visible(timeout=90_000)


def _assert_mode_content(page, mode: str) -> None:
    """Assert rendered content unique to the requested route mode."""
    from playwright.sync_api import expect

    expected = {
        "atlas": ("text", "Atlas Workspace"),
        "dashboard": ("heading", "Dashboard Workspace"),
        "check_in": ("button", "1. Review"),
        "daily": ("paragraph", "Daily Report"),
        "ritual": ("button", "1. Review"),
        "timeline": ("heading", "Recent work logs"),
        "weekly": ("paragraph", "Weekly Report"),
        "retrobox": ("label", "Retro content"),
    }
    locator_kind, label = expected[mode]
    if locator_kind == "heading":
        locator = page.get_by_role("heading", name=label, exact=True)
    elif locator_kind == "button":
        locator = page.get_by_role("button", name=label, exact=True)
    elif locator_kind == "paragraph":
        locator = page.locator("p.kicker").filter(has_text=label).first
    elif locator_kind == "label":
        locator = page.get_by_text(label, exact=True)
    else:
        locator = page.get_by_text(label, exact=True)
    expect(locator).to_be_visible(timeout=90_000)

    # Assert each route's own substantive panel too; URL alone is not evidence
    # that the intended route UI mounted.
    detail = {
        "atlas": page.get_by_text("Focus Map", exact=True),
        "dashboard": page.get_by_text("Execution Completion", exact=True),
        "check_in": page.get_by_role("button", name="2. Check-Ins", exact=True),
        "daily": page.get_by_role("heading", name="Time Distribution", exact=True),
        "ritual": page.get_by_role("button", name="2. Check-Ins", exact=True),
        "timeline": page.get_by_placeholder(
            "Filter timeline by initiative, owner, objective, goal, or status"
        ),
        "weekly": page.get_by_role("button", name="Export Weekly PDF", exact=True),
        "retrobox": page.get_by_role("button", name="Add retrospective", exact=True),
    }[mode]
    expect(detail).to_be_visible(timeout=90_000)


def _exercise_route_surfaces(page, app_url: str) -> None:
    from playwright.sync_api import expect

    route_paths = {
        "dashboard": "/dashboard",
        "daily": "/daily",
        "timeline": "/timeline",
        "retrobox": "/retrobox",
    }
    for mode, route_path in route_paths.items():
        page.goto(
            f"{app_url}{route_path}", wait_until="domcontentloaded", timeout=90_000
        )
        _assert_mode_content(page, mode)

    page.goto(f"{app_url}/admin", wait_until="domcontentloaded", timeout=90_000)
    expect(
        page.get_by_role("heading", name="Platform Controls", exact=True)
    ).to_be_visible(timeout=90_000)

    page.get_by_role("button", name="Users", exact=True).click()
    expect(page.locator("strong").filter(has_text="E2E Manager")).to_be_visible(
        timeout=90_000
    )

    page.get_by_role("button", name="Teams", exact=True).click()
    expect(page.get_by_text("No teams found.", exact=True)).to_be_visible(
        timeout=90_000
    )

    page.get_by_role("button", name="Backup", exact=True).click()
    expect(
        page.get_by_role("button", name="Download Backup JSON", exact=True)
    ).to_be_visible(timeout=90_000)
    expect(page.get_by_role("button", name="Restore Backup", exact=True)).to_be_visible(
        timeout=90_000
    )
    with page.expect_download() as backup_download:
        page.get_by_role("button", name="Download Backup JSON", exact=True).click()
    download = backup_download.value
    assert download.suggested_filename.startswith("okr_backup_")
    backup_path = download.path()
    assert backup_path is not None
    backup = json.loads(Path(backup_path).read_text(encoding="utf-8"))
    assert backup["format"] == "okr-db-backup/v1"
    assert "e2e_admin" in {user["username"] for user in backup["tables"]["user"]}
    assert all(user["password_hash"] == "REDACTED" for user in backup["tables"]["user"])

    page.get_by_role("button", name="Audit", exact=True).click()
    expect(page.get_by_text("Audit summary", exact=True)).to_be_visible(timeout=90_000)
    refresh_summary = page.get_by_role("button", name="Refresh Summary", exact=True)
    expect(refresh_summary).to_be_visible(timeout=90_000)
    with page.expect_response(
        lambda response: "/api/backend/v1/read/query" in response.url
        and "audit.summary" in (response.request.post_data or "")
    ) as audit_response:
        refresh_summary.click()
    assert audit_response.value.ok, (
        f"Audit summary refresh failed: HTTP {audit_response.value.status}"
    )
    audit_summary = audit_response.value.json()
    assert isinstance(audit_summary.get("total_events"), int)
    assert audit_summary["total_events"] > 0
    recent_events = audit_summary.get("recent_events")
    assert isinstance(recent_events, list) and recent_events
    audit_event_count = (
        page.locator(".report-card").filter(has_text="Events").locator("strong")
    )
    expect(audit_event_count).to_have_text(
        str(audit_summary["total_events"]), timeout=90_000
    )
    latest_event = recent_events[0]
    event_label = f"{latest_event['action']} / {latest_event['entity']}"
    recent_events_panel = page.get_by_text("Recent events", exact=True).locator("..")
    latest_event_label = recent_events_panel.locator(".report-list-row").first.locator(
        "strong"
    )
    expect(latest_event_label).to_have_text(event_label, timeout=90_000)


def test_signed_in_password_change_ends_session_and_requires_login(
    e2e_stack: E2EStack,
) -> None:
    """A wrong current password fails; a real change forces signing in again."""
    from playwright.sync_api import expect, sync_playwright

    chromium_path = _resolve_chromium_executable()
    launch_kwargs: dict[str, object] = {"headless": True}
    if chromium_path:
        launch_kwargs["executable_path"] = chromium_path
    new_password = f"Aa1!{credential_password('e2e_password_change')}"
    wrong_password = f"Aa1!{credential_password('e2e_wrong_current_password')}"
    operation_path = "/api/backend/v1/auth/change-password"

    with sync_playwright() as playwright:
        browser = _launch_chromium(playwright.chromium, launch_kwargs)
        try:
            context = browser.new_context(viewport={"width": 1600, "height": 1000})
            page = context.new_page()
            page.goto(
                f"{e2e_stack.app_url}/login",
                wait_until="domcontentloaded",
                timeout=90_000,
            )
            _login(page, _PASSWORD_CHANGE_USERNAME, _PASSWORD_CHANGE_INITIAL_PASSWORD)

            page.get_by_role("button", name="Change password", exact=True).click()
            current_field = page.get_by_label("Current password", exact=True)
            new_field = page.get_by_label("New password", exact=True)
            confirm_field = page.get_by_label("Confirm new password", exact=True)
            submit = page.get_by_role("button", name="Change password", exact=True)
            expect(submit).to_be_disabled()
            current_field.fill(wrong_password)
            new_field.fill(new_password)
            confirm_field.fill(new_password)
            with page.expect_response(
                lambda response: response.url == f"{e2e_stack.app_url}{operation_path}"
                and response.request.method == "POST"
            ) as denied_response:
                submit.click()
            assert denied_response.value.status == 401
            expect(
                page.get_by_text("Password change failed:", exact=False)
            ).to_be_visible()

            current_field.fill(_PASSWORD_CHANGE_INITIAL_PASSWORD)
            with page.expect_response(
                lambda response: response.url == f"{e2e_stack.app_url}{operation_path}"
                and response.request.method == "POST"
            ) as changed_response:
                submit.click()
            assert changed_response.value.status == 200
            assert changed_response.value.json() == {"updated": True}

            # The change invalidated the session that made it: the browser is sent
            # back to the sign-in form rather than into the shell.
            expect(
                page.get_by_role("button", name="Sign in", exact=True)
            ).to_be_visible(timeout=90_000)

            # Reload sends the old browser cookie through SPA -> BFF again, and the
            # backend must refuse it because its token version is stale.
            with page.expect_response(
                lambda response: response.url == f"{e2e_stack.app_url}/api/session/me"
                and response.request.method == "GET"
            ) as session_response:
                page.reload(wait_until="domcontentloaded", timeout=90_000)
            assert session_response.value.status == 401

            # The new password starts a fresh session.
            _login(page, _PASSWORD_CHANGE_USERNAME, new_password)
            context.close()
        finally:
            browser.close()


def test_role_route_surfaces_and_admin_access(e2e_stack: E2EStack) -> None:
    from playwright.sync_api import expect, sync_playwright

    chromium_path = _resolve_chromium_executable()
    launch_kwargs: dict[str, object] = {"headless": True}
    if chromium_path:
        launch_kwargs["executable_path"] = chromium_path
    with sync_playwright() as playwright:
        browser = _launch_chromium(playwright.chromium, launch_kwargs)

        try:
            for role in ("admin", "manager", "member"):
                context = browser.new_context(viewport={"width": 1600, "height": 1000})
                page = context.new_page()
                username, password = _E2E_ROLES[role]
                page.goto(
                    f"{e2e_stack.app_url}/login",
                    wait_until="domcontentloaded",
                    timeout=90_000,
                )
                _login(page, username=username, password=password)

                for mode, route_path in {
                    "atlas": "/",
                    "dashboard": "/dashboard",
                    "check_in": "/check-in",
                    "daily": "/daily",
                    "ritual": "/ritual",
                    "timeline": "/timeline",
                    "weekly": "/weekly",
                    "retrobox": "/retrobox",
                }.items():
                    page.goto(
                        f"{e2e_stack.app_url}{route_path}",
                        wait_until="domcontentloaded",
                        timeout=90_000,
                    )
                    _assert_mode_content(page, mode)

                if role == "admin":
                    page.goto(
                        f"{e2e_stack.app_url}/admin",
                        wait_until="domcontentloaded",
                        timeout=90_000,
                    )
                    _exercise_route_surfaces(page, e2e_stack.app_url)
                elif role == "manager":
                    page.goto(
                        f"{e2e_stack.app_url}/admin",
                        wait_until="domcontentloaded",
                        timeout=90_000,
                    )
                    expect(
                        page.get_by_role("heading", name="Cycles", exact=True)
                    ).to_be_visible(timeout=90_000)
                    for restricted_tab in ("Users", "Teams", "Backup", "Audit"):
                        expect(
                            page.get_by_role("button", name=restricted_tab, exact=True)
                        ).to_have_count(0)
                else:
                    page.goto(
                        f"{e2e_stack.app_url}/admin",
                        wait_until="domcontentloaded",
                        timeout=90_000,
                    )
                    expect(
                        page.get_by_role(
                            "heading", name="Platform Controls", exact=True
                        )
                    ).to_have_count(0, timeout=15_000)
                    expect(
                        page.get_by_role("heading", name="Cycles", exact=True)
                    ).to_have_count(0, timeout=15_000)
                    expect(page).to_have_url(
                        re.compile(rf"^{re.escape(e2e_stack.app_url)}/(?:\?.*)?$"),
                        timeout=90_000,
                    )
                    _assert_mode_content(page, "atlas")
                    expect(
                        page.get_by_role(
                            "heading", name="Platform Controls", exact=True
                        )
                    ).to_have_count(0, timeout=15_000)
                    expect(
                        page.get_by_role("button", name="Sign out", exact=True)
                    ).to_be_visible(timeout=90_000)
                context.close()
        finally:
            browser.close()


def test_atlas_deep_link_and_rendered_alignment(e2e_stack: E2EStack) -> None:
    from playwright.sync_api import expect, sync_playwright

    chromium_path = _resolve_chromium_executable()
    launch_kwargs: dict[str, object] = {"headless": True}
    if chromium_path:
        launch_kwargs["executable_path"] = chromium_path
    with sync_playwright() as playwright:
        browser = _launch_chromium(playwright.chromium, launch_kwargs)

        try:
            page = browser.new_page(viewport={"width": 1600, "height": 1000})
            page.goto(
                f"{e2e_stack.app_url}/login",
                wait_until="domcontentloaded",
                timeout=90_000,
            )
            _login(page, *_E2E_ROLES["admin"])

            # Load a supported cycle/node deep link directly, then reload it.
            deep_link = f"{e2e_stack.app_url}/?cycle=1&sel=goal_1"
            page.goto(deep_link, wait_until="domcontentloaded", timeout=90_000)
            selected_goal = page.locator(
                "button.orbit-map__node-label[aria-pressed=true]"
            )
            expect(selected_goal).to_contain_text("E2E Admin Goal", timeout=90_000)
            page.reload(wait_until="domcontentloaded", timeout=90_000)
            expect(
                page.locator("button.orbit-map__node-label[aria-pressed=true]")
            ).to_contain_text("E2E Admin Goal", timeout=90_000)

            # Alignment is asserted within the rendered Inspector, using the
            # objective's seeded parent and child hierarchy.
            page.goto(
                f"{e2e_stack.app_url}/?cycle=1&sel=objective_1",
                wait_until="domcontentloaded",
                timeout=90_000,
            )
            alignment_statuses: list[int] = []

            def _capture_alignment_response(response) -> None:
                if not response.url.endswith("/api/backend/v1/read/query"):
                    return
                try:
                    payload = response.request.post_data_json
                except Exception:
                    return
                if (
                    isinstance(payload, dict)
                    and payload.get("kind") == "alignments.context"
                ):
                    alignment_statuses.append(int(response.status))

            page.on("response", _capture_alignment_response)
            page.locator("button.orbit-map__node-label").filter(
                has_text="E2E Admin Objective"
            ).dblclick()
            inspector = page.get_by_role("dialog", name="Inspector")
            expect(inspector).to_be_visible(timeout=15_000)
            expect(inspector.get_by_text("Alignment", exact=True)).to_be_visible(
                timeout=15_000
            )
            rendered_alignment_edge = inspector.get_by_text(
                "2 -> 1 (SUPPORTS)", exact=False
            )
            try:
                expect(rendered_alignment_edge).to_be_visible(timeout=15_000)
            except AssertionError as exc:
                raise AssertionError(
                    "The Inspector did not render the seeded objective alignment edge. "
                    f"alignments.context response statuses={alignment_statuses!r}; "
                    f"Inspector text={inspector.inner_text()!r}; "
                    f"backend.log tail:\n{_read_log_tail(e2e_stack.backend_log_path)}"
                ) from exc
        finally:
            browser.close()


def test_inspector_work_history_rtl(e2e_stack: E2EStack) -> None:
    from playwright.sync_api import expect, sync_playwright

    chromium_path = _resolve_chromium_executable()
    launch_kwargs: dict[str, object] = {"headless": True}
    if chromium_path:
        launch_kwargs["executable_path"] = chromium_path
    with sync_playwright() as playwright:
        browser = _launch_chromium(playwright.chromium, launch_kwargs)

        try:
            page = browser.new_page(viewport={"width": 1600, "height": 1000})
            page.goto(
                f"{e2e_stack.app_url}/login",
                wait_until="domcontentloaded",
                timeout=90_000,
            )
            _login(page, *_E2E_ROLES["admin"])

            # The work-history summary is an actual rendered Inspector row,
            # exercising the application's RTL direction/alignment behavior.
            page.goto(
                f"{e2e_stack.app_url}/?cycle=1&sel=task_1",
                wait_until="domcontentloaded",
                timeout=90_000,
            )
            page.locator("button.orbit-map__node-label").filter(
                has_text="E2E Admin Focus Task"
            ).dblclick()
            inspector = page.get_by_role("dialog", name="Inspector")
            expect(inspector).to_be_visible(timeout=90_000)
            work_history = inspector.get_by_text("Work History", exact=True)
            expect(work_history).to_be_visible(timeout=90_000)
            rtl_summary = "جلسهٔ تمرکز برای هدف تیم"
            rtl_entry = inspector.locator("details").filter(has_text=rtl_summary)
            expect(rtl_entry).to_be_visible(timeout=90_000)
            rtl_entry.locator("summary").click()
            rtl_content = rtl_entry.locator("p").filter(has_text=rtl_summary)
            expect(rtl_content).to_be_visible(timeout=90_000)
            rendered_rtl_style = rtl_content.evaluate(
                "element => ({ direction: getComputedStyle(element).direction, textAlign: getComputedStyle(element).textAlign })"
            )
            assert rendered_rtl_style == {"direction": "rtl", "textAlign": "right"}
        finally:
            browser.close()


@pytest.mark.parametrize(
    ("role"),
    ["admin", "manager", "member"],
    ids=["admin", "manager", "member"],
)
def test_role_based_spa_critical_paths(e2e_stack: E2EStack, role: str) -> None:
    from playwright.sync_api import expect, sync_playwright

    chromium_path = _resolve_chromium_executable()
    launch_kwargs: dict[str, object] = {"headless": True}
    if chromium_path:
        launch_kwargs["executable_path"] = chromium_path
    with sync_playwright() as playwright:
        browser = _launch_chromium(playwright.chromium, launch_kwargs)

        context = browser.new_context(viewport={"width": 1600, "height": 1000})
        page = context.new_page()
        username, password = _E2E_ROLES[role]
        page.goto(
            f"{e2e_stack.app_url}/login", wait_until="domcontentloaded", timeout=90_000
        )

        _login(page, username=username, password=password)
        _run_timer_path(page)
        _run_check_in_path(page, expected_kr_title=f"E2E {role.title()} Key Result")
        _run_weekly_job_path(page)

        if role == "admin":
            _run_admin_mutation_path(page)
        else:
            expect(page.get_by_role("button", name="Admin")).to_have_count(
                0, timeout=10_000
            )
            expect(page.get_by_role("button", name="Admin")).to_have_count(
                0, timeout=10_000
            )

        page.get_by_role("button", name="Sign out", exact=True).click()
        expect(page).to_have_url(
            re.compile(rf"^{re.escape(e2e_stack.app_url)}/login(?:\?.*)?$"),
            timeout=30_000,
        )
        expect(page.get_by_role("button", name="Sign in", exact=True)).to_be_visible(
            timeout=90_000
        )

        context.close()
        browser.close()


def test_authenticated_shell_navigation_is_usable_while_atlas_snapshot_is_pending(
    e2e_stack: E2EStack,
) -> None:
    from playwright.sync_api import Error, expect, sync_playwright

    chromium_path = _resolve_chromium_executable()
    launch_kwargs: dict[str, object] = {"headless": True}
    if chromium_path:
        launch_kwargs["executable_path"] = chromium_path

    with sync_playwright() as playwright:
        browser = _launch_chromium(playwright.chromium, launch_kwargs)

        context = browser.new_context(viewport={"width": 1600, "height": 1000})
        page = context.new_page()
        page.add_init_script(
            """
            (() => {
              const nativeFetch = window.fetch.bind(window);
              const gate = { pending: false, release: null, intercepted: 0 };
              window.__atlasSnapshotFetchGate = gate;
              window.fetch = (input, init) => {
                const requestUrl = typeof input === "string" ? input : input.url;
                const url = new URL(requestUrl, window.location.href);
                if (
                  url.pathname === "/api/backend/v1/read/atlas/snapshot" &&
                  gate.intercepted === 0
                ) {
                  gate.intercepted += 1;
                  gate.pending = true;
                  return new Promise((resolve, reject) => {
                    gate.release = () => {
                      gate.pending = false;
                      gate.release = null;
                      nativeFetch(input, init).then(resolve, reject);
                    };
                  });
                }
                return nativeFetch(input, init);
              };
            })();
            """
        )
        try:
            page.goto(
                f"{e2e_stack.app_url}/login",
                wait_until="domcontentloaded",
                timeout=90_000,
            )
            _login(page, *_E2E_ROLES["admin"])

            page.wait_for_function(
                """() => {
                  const gate = window.__atlasSnapshotFetchGate;
                  return gate && gate.pending === true && gate.intercepted === 1;
                }""",
                timeout=90_000,
            )
            expect(
                page.get_by_role("button", name="Sign out", exact=True)
            ).to_be_visible(timeout=90_000)
            dashboard_button = page.get_by_role("button", name="Dashboard", exact=True)
            expect(dashboard_button).to_be_visible(timeout=90_000)

            dashboard_button.click()
            expect(
                page.get_by_role("heading", name="Dashboard Workspace", exact=True)
            ).to_be_visible(timeout=90_000)
            assert page.evaluate("window.__atlasSnapshotFetchGate.pending"), (
                "the initial Atlas snapshot read should remain pending during navigation"
            )
        finally:
            # Ensure a failed assertion cannot leave the page waiting on the gated fetch.
            try:
                page.evaluate(
                    """() => {
                      const gate = window.__atlasSnapshotFetchGate;
                      if (gate && typeof gate.release === "function") gate.release();
                    }"""
                )
            except Error:
                pass
            context.close()
            browser.close()


def test_authenticated_shell_request_waterfall(e2e_stack: E2EStack) -> None:
    """Pin deterministic shell request relations without imposing timing budgets."""
    from urllib.parse import urlsplit

    from playwright.sync_api import Error, expect, sync_playwright

    chromium_path = _resolve_chromium_executable()
    launch_kwargs: dict[str, object] = {"headless": True}
    if chromium_path:
        launch_kwargs["executable_path"] = chromium_path

    safe_read_kinds = {"cycles.all", "cycles.active", "users.all", "teams.all"}
    event_rows: list[tuple[int, str, str]] = []
    request_identities: dict[int, str] = {}
    session_start_rows: dict[int, int] = {}
    session_source_routes: dict[int, str | None] = {}
    session_response_identities: dict[int, str] = {}

    with sync_playwright() as playwright:
        browser = _launch_chromium(playwright.chromium, launch_kwargs)

        try:
            context = browser.new_context(viewport={"width": 1600, "height": 1000})
            page = context.new_page()
            sequence = 0

            page.add_init_script(
                """
                (() => {
                  const nativeSetInterval = window.setInterval;
                  const nativeClearInterval = window.clearInterval;
                  const snapshotPollIntervals = [];
                  window.__snapshotPollIntervals = snapshotPollIntervals;
                  window.setInterval = function (callback, delay, ...args) {
                    const handle = nativeSetInterval.call(this, callback, delay, ...args);
                    if (delay === 45_000 || delay === 600_000) {
                      snapshotPollIntervals.push({ handle, delay, cleared: false });
                    }
                    return handle;
                  };
                  window.clearInterval = function (handle) {
                    for (const interval of snapshotPollIntervals) {
                      if (interval.handle === handle) interval.cleared = true;
                    }
                    return nativeClearInterval.call(this, handle);
                  };
                })();
                """
            )

            def _safe_identity(request) -> str | None:
                parsed_url = urlsplit(request.url)
                if parsed_url.path == "/api/session/me" and request.method == "GET":
                    return "session.me"
                if (
                    parsed_url.path == "/api/backend/v1/read/query"
                    and request.method == "POST"
                ):
                    try:
                        payload = request.post_data_json
                    except Exception:
                        return None
                    if (
                        isinstance(payload, dict)
                        and payload.get("kind") in safe_read_kinds
                    ):
                        # Record only this allowlisted operation name. Do not retain
                        # the request body, query string, headers, or credentials.
                        return str(payload["kind"])
                return None

            def _record(phase: str, identity: str) -> int:
                nonlocal sequence
                sequence += 1
                event_rows.append((sequence, phase, identity))
                return len(event_rows) - 1

            def _count(phase: str, identity: str) -> int:
                return sum(
                    1
                    for _, observed_phase, observed_identity in event_rows
                    if observed_phase == phase and observed_identity == identity
                )

            def _wait_for_finishes(identities: tuple[str, ...]) -> None:
                # This is only a bounded readiness wait; elapsed time is never
                # measured or compared as part of the waterfall contract.
                for _ in range(1800):
                    if all(_count("finish", identity) >= 1 for identity in identities):
                        return
                    page.wait_for_timeout(50)
                raise AssertionError(
                    "Expected browser requests did not finish: "
                    f"{identities!r}; observed safe events={event_rows!r}"
                )

            def _request_started(request) -> None:
                identity = _safe_identity(request)
                if identity is None:
                    return
                request_key = id(request)
                request_identities[request_key] = identity
                if identity == "session.me":
                    try:
                        source_path = urlsplit(request.frame.url).path
                    except (Error, AttributeError):
                        source_path = None
                    session_source_routes[request_key] = source_path
                    session_start_rows[request_key] = _record(
                        "start", "session.me.pending"
                    )
                    return
                _record("start", identity)

            def _response_received(response) -> None:
                request_key = id(response.request)
                if request_identities.get(request_key) != "session.me":
                    return
                status = int(response.status)
                identity = _session_read_identity(
                    session_source_routes.get(request_key), status
                )
                session_response_identities[request_key] = identity
                row_index = session_start_rows.get(request_key)
                if row_index is not None:
                    sequence_number, phase, _ = event_rows[row_index]
                    event_rows[row_index] = (sequence_number, phase, identity)

            def _request_finished(request) -> None:
                request_key = id(request)
                identity = request_identities.get(request_key)
                if identity is not None:
                    if identity == "session.me":
                        identity = session_response_identities.get(
                            request_key, "session.me.unexpected"
                        )
                    _record("finish", identity)

            def _request_failed(request) -> None:
                identity = request_identities.get(id(request))
                if identity is not None:
                    if identity == "session.me":
                        identity = "session.me.unexpected"
                        row_index = session_start_rows.get(id(request))
                        if row_index is not None:
                            sequence_number, phase, _ = event_rows[row_index]
                            event_rows[row_index] = (
                                sequence_number,
                                phase,
                                identity,
                            )
                    _record("failed", identity)

            page.on("request", _request_started)
            page.on("response", _response_received)
            page.on("requestfinished", _request_finished)
            page.on("requestfailed", _request_failed)

            with page.expect_response(
                lambda response: (
                    urlsplit(response.url).path == "/api/session/me"
                    and response.status == 401
                ),
                timeout=90_000,
            ):
                page.goto(
                    f"{e2e_stack.app_url}/login",
                    wait_until="domcontentloaded",
                    timeout=90_000,
                )
            _wait_for_finishes(("session.me.login_probe",))
            _login(page, *_E2E_ROLES["admin"])
            expect(
                page.get_by_role("button", name="Sign out", exact=True)
            ).to_be_visible(timeout=90_000)

            def _wait_for_shell_render() -> None:
                # The visible heading above proves route content committed; two
                # animation frames then let post-commit effects run before the
                # request ledger is inspected, without a wall-clock quiet period.
                page.evaluate(
                    """() => new Promise(resolve => {
                        requestAnimationFrame(() => requestAnimationFrame(resolve));
                    })"""
                )

            def _snapshot_poll_state() -> list[dict[str, object]]:
                return page.evaluate(
                    """() => window.__snapshotPollIntervals.map(({handle, delay, cleared}) => ({
                      handle,
                      delay,
                      cleared,
                    }))"""
                )

            def _wait_for_snapshot_poll() -> list[dict[str, object]]:
                page.wait_for_function(
                    """() => window.__snapshotPollIntervals.filter(
                      ({cleared}) => !cleared
                    ).length === 1""",
                    timeout=90_000,
                )
                intervals = _snapshot_poll_state()
                active_intervals = [
                    interval for interval in intervals if not interval["cleared"]
                ]
                assert len(active_intervals) == 1, (
                    "expected one active snapshot poll interval before warm "
                    f"navigation; observed={intervals!r}"
                )
                assert active_intervals[0]["delay"] in (45_000, 600_000), intervals
                return intervals

            def _assert_parallel_pair(first: str, second: str) -> None:
                first_start = [
                    ordinal
                    for ordinal, phase, identity in event_rows
                    if phase == "start" and identity == first
                ]
                second_start = [
                    ordinal
                    for ordinal, phase, identity in event_rows
                    if phase == "start" and identity == second
                ]
                first_finish = [
                    ordinal
                    for ordinal, phase, identity in event_rows
                    if phase == "finish" and identity == first
                ]
                second_finish = [
                    ordinal
                    for ordinal, phase, identity in event_rows
                    if phase == "finish" and identity == second
                ]
                assert len(first_start) == len(first_finish) == 1, event_rows
                assert len(second_start) == len(second_finish) == 1, event_rows
                assert max(first_start[0], second_start[0]) < min(
                    first_finish[0], second_finish[0]
                ), (
                    f"{first} and {second} should both start before either finishes: {event_rows!r}"
                )

            _wait_for_finishes(
                (
                    "session.me.login_probe",
                    "session.me",
                    "cycles.all",
                    "cycles.active",
                )
            )
            assert _count("start", "session.me.login_probe") == 1, event_rows
            assert _count("finish", "session.me.login_probe") == 1, event_rows
            assert _count("start", "session.me") == 1, event_rows
            assert _count("finish", "session.me") == 1, event_rows
            assert _count("start", "session.me.unexpected") == 0, event_rows
            assert _count("finish", "session.me.unexpected") == 0, event_rows
            assert _count("failed", "session.me.unexpected") == 0, event_rows
            assert _count("start", "cycles.all") == 1, event_rows
            assert _count("finish", "cycles.all") == 1, event_rows
            assert _count("start", "cycles.active") == 1, event_rows
            assert _count("finish", "cycles.active") == 1, event_rows
            _assert_parallel_pair("cycles.all", "cycles.active")
            initial_session_reads = _count("finish", "session.me")
            assert initial_session_reads == 1, event_rows

            # Entering admin asks for the same cycle pair plus users/teams.
            # The cycle pair is already warm and shared with shell bootstrap;
            # independent admin reads should start in parallel.
            page.get_by_role("button", name="Admin", exact=True).click()
            expect(
                page.get_by_role("heading", name="Platform Controls", exact=True)
            ).to_be_visible(timeout=90_000)
            _wait_for_shell_render()
            _wait_for_finishes(("users.all", "teams.all"))
            assert _count("start", "session.me.login_probe") == 1, event_rows
            assert _count("finish", "session.me.login_probe") == 1, event_rows
            assert _count("start", "session.me") == 1, event_rows
            assert _count("finish", "session.me") == 1, event_rows
            assert _count("start", "session.me.unexpected") == 0, event_rows
            assert _count("finish", "session.me.unexpected") == 0, event_rows
            assert _count("failed", "session.me.unexpected") == 0, event_rows
            assert _count("start", "cycles.all") == 1, event_rows
            assert _count("finish", "cycles.all") == 1, event_rows
            assert _count("start", "cycles.active") == 1, event_rows
            assert _count("finish", "cycles.active") == 1, event_rows
            assert _count("start", "users.all") == 1, event_rows
            assert _count("finish", "users.all") == 1, event_rows
            assert _count("start", "teams.all") == 1, event_rows
            assert _count("finish", "teams.all") == 1, event_rows
            _assert_parallel_pair("users.all", "teams.all")

            warm_counts = {
                identity: _count("start", identity)
                for identity in (
                    "session.me.login_probe",
                    "session.me",
                    "cycles.all",
                    "cycles.active",
                    "users.all",
                    "teams.all",
                )
            }
            assert warm_counts["session.me"] == initial_session_reads, event_rows
            initial_snapshot_poll = _wait_for_snapshot_poll()

            # Use the in-shell buttons, not document reloads, to prove that warm
            # navigation does not refetch session or cached shell resources.
            page.get_by_role("button", name="Dashboard", exact=True).click()
            expect(
                page.get_by_role("heading", name="Dashboard Workspace", exact=True)
            ).to_be_visible(timeout=90_000)
            _wait_for_shell_render()
            page.get_by_role("button", name="Admin", exact=True).click()
            expect(
                page.get_by_role("heading", name="Platform Controls", exact=True)
            ).to_be_visible(timeout=90_000)
            _wait_for_shell_render()
            page.get_by_role("button", name="Dashboard", exact=True).click()
            expect(
                page.get_by_role("heading", name="Dashboard Workspace", exact=True)
            ).to_be_visible(timeout=90_000)
            _wait_for_shell_render()

            final_snapshot_poll = _snapshot_poll_state()
            assert final_snapshot_poll == initial_snapshot_poll, (
                "warm client-side navigation cleared or replaced the snapshot poll "
                f"interval: before={initial_snapshot_poll!r}, "
                f"after={final_snapshot_poll!r}"
            )

            final_counts = {
                identity: _count("start", identity) for identity in warm_counts
            }
            assert final_counts == warm_counts, (
                "warm client-side navigation refetched shared shell resources: "
                f"before={warm_counts!r}, after={final_counts!r}, events={event_rows!r}"
            )
            assert _count("start", "session.me.unexpected") == 0, event_rows
            assert _count("finish", "session.me.unexpected") == 0, event_rows
            assert _count("failed", "session.me.unexpected") == 0, event_rows
            assert all(_count("failed", identity) == 0 for identity in final_counts), (
                event_rows
            )
            context.close()
        finally:
            browser.close()
