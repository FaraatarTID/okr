# Launcher and Runtime Command Matrix

Documentation HQ: [README](../README.md)

Status: `CURRENT` (P0-04 historical handoff — see the architecture status ledger).

This matrix maps supported operator journeys to one documented replacement
command. Wrappers remain supported while their user-facing journeys are still
needed; they delegate process selection and startup to the canonical runtime
contracts.

| Journey | Preferred command | Compatibility wrapper | Canonical processes | Stop/recovery |
|---|---|---|---|---|
| Self-hosted Docker Compose stack | `just start` | `scripts/windows/run_hybrid_app.bat` | `backend_app.run_api`, `backend_app.worker`, `spa-bff`, `spa-web` | `just stop`; `just health` displays Compose state |
| Local multi-process development | `scripts/windows/run_hybrid_app_local.bat` | Launcher UI local mode | `backend_app.run_api`, `backend_app.worker`, package dev scripts | `scripts/windows/stop_hybrid_app_local.bat` |
| Operator UI for Docker/local selection | `scripts/windows/run_okr_ui.bat` | `scripts/okr-launcher-ui.ps1` | Delegates to the Docker or local journey above | Use the UI Stop action or the journey-specific stop command |
| API-only development | `python -m backend_app.run_api` | None | `backend_app.run_api` | Stop the process; review API health/logs |
| Worker-only development | `python -m backend_app.worker` | None | `backend_app.worker` | Stop the process; review worker logs |

## Boundary rules

- `just start` and `scripts/windows/run_hybrid_app.bat` own Docker Compose start
  only; they do not assemble the FastAPI application. They start
  `backend-api`, `backend-worker`, `spa-bff`, and `spa-web`, not the `postgres`
  service. The configured database must already be running and reachable.
- `scripts/windows/run_hybrid_app.bat` ignores arguments. It validates or creates
  env/secrets files, runs the runtime config gate, starts the Compose stack with
  `up -d --build`, and opens the browser. It is **not** a read-only status
  command. Use `just health` (Compose state only) for inspection; use
  `docker compose -f deploy/docker/docker-compose.yml ps` or the service logs
  for detail.
- `scripts/windows/run_hybrid_app_local.bat` owns local process orchestration
  only; application construction remains in `backend_app.main`. Its
  `OKR_LOCAL_DB_FALLBACK` defaults to `true`; set it to `false` when a failed
  PostgreSQL connection must stop startup.
- `scripts/windows/run_okr_ui.bat` and `scripts/okr-launcher-ui.ps1` own
  operator interaction only.
- The retired root `app.py` facade was never a supported server startup command.
- Any wrapper removal requires replacement-path evidence, supported-journey
  confirmation, and a rollback note.
- The disposable SaaS lifecycle commands were retired on 2026-12-20 with the
  fleet control-plane pruning; see
  [SOLO_MAINTAINER_SIMPLIFICATION.md](architecture/SOLO_MAINTAINER_SIMPLIFICATION.md).

## Evidence

- [runtime-entrypoint-contract.md](runtime-entrypoint-contract.md) defines the canonical process contracts.
- [compatibility-callers.md](compatibility-callers.md) records wrapper references and migration disposition.
- [test_hybrid_app_launcher_script.py](../tests/test_hybrid_app_launcher_script.py) covers the Windows wrapper contracts.
- `justfile` provides the canonical Compose `start`, `stop`, `health`, and quality-gate commands.

