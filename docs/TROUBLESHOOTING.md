Documentation HQ: [README](../README.md)

Lifecycle: Operational | Owner: Platform/Operations | Last reviewed: 2026-12-26

Troubleshooting
===============

Use this page for startup, connectivity, UI, and migration diagnostics. For the
supported deployment model and configuration requirements, see
[DEPLOYMENT.md](../DEPLOYMENT.md) and
[CONFIG_REFERENCE.md](CONFIG_REFERENCE.md).

Runtime scope
-------------

The supported runtime is `spa-web` + `spa-bff` + `backend-api` +
`backend-worker` + a dedicated PostgreSQL database. All browser reads and writes
go through `spa-bff`. If the backend is unavailable, the application fails
closed; there is no local read, mutation, Streamlit, or in-process proxy
fallback.

Startup and preflight
---------------------

### Backend exits with a database URL error

- Confirm `OKR_DATABASE_URL` is set, uses `postgresql+psycopg://`, and includes a
  host.
- If you use the Compose bundled `postgres` service, set
  `OKR_ALLOW_NON_SUPABASE_DB=true`. Without it, startup's provider guard reports
  `Supabase pooler URL is required for runtime database connections.`
- If you use Supabase, use its transaction-pooler URL (`:6543`,
  `sslmode=require`) and a least-privilege user. Leave
  `OKR_ALLOW_NON_SUPABASE_DB=false` so strict validation remains on.
- If your provider is neither Supabase nor Compose's bundled PostgreSQL, set
  `OKR_ALLOW_NON_SUPABASE_DB=true` and enforce database isolation and network
  access outside the application.
- URL-encode special characters in database passwords.

### Runtime preflight reports configuration errors

`OKR_STRICT_RUNTIME_PREFLIGHT` is enabled by default. Set it to `0` only for
temporary diagnosis; production deployments should keep it strict.

- `OKR_DATA_ACCESS_MODE`: only `database` is accepted. The removed
  `supabase_api` mode stops startup.
- `PDF_METHOD=pdfshift` without `PDFSHIFT_API_KEY`: set `PDFSHIFT_API_KEY` in the
  environment (or config key `pdfshift_api_key`). A PDF renderer problem is
  logged as a warning and HTML export remains available; it does not stop the
  backend.
- `PDF_METHOD=chromium` without Playwright/Chromium: install the Playwright
  package and a Chromium binary. The default backend image omits both; rebuild
  with `--build-arg INSTALL_BROWSER_GROUP=true` and set
  `OKR_CHROMIUM_EXECUTABLE_PATH`. Locally, `uv sync --group browser` (or
  `--group dev`) installs the package; the browser binary is still external.
- `OKR_BACKEND_SECURITY_STATE_BACKEND must be database`: production requires
  `database`. `memory` is for local disposable development; `redis` is removed.
- Missing/duplicate signing secrets: set distinct values for
  `OKR_BACKEND_SERVICE_TOKEN` and `OKR_BACKEND_SIGNING_SECRET`. When request
  signing is enforced, both `spa-bff` and `backend-api` must hold the same
  values.
- Missing bootstrap password: production requires
  `OKR_BOOTSTRAP_ADMIN_PASSWORD` and the strong-password policy (at least 12
  characters with upper/lower case, a number, and a symbol). Use a development
  environment name only for a disposable stack.

### Compose services start and then exit

Check the service logs and health:

```bash
docker compose -f deploy/docker/docker-compose.yml ps
docker compose -f deploy/docker/docker-compose.yml logs backend-api backend-worker
docker compose -f deploy/docker/docker-compose.yml logs spa-bff spa-web
```

Common causes are placeholder values left in `deploy/docker/.env`, a blank
`OKR_DATABASE_URL`, a missing `BFF_SESSION_SECRET` in production, a weak or
missing bootstrap admin password, or the bundled-database provider flag
described above. `just health` checks the running stack.

Blank page or reconnecting loop
-------------------------------

- Load the page from the configured public origin and fully reload it
  (`Ctrl+F5`) after upgrading the web image.
- Check `spa-web` and `spa-bff` logs. A failed BFF session or backend
  connectivity error is deliberately fail-closed.
- Check the reverse proxy forwards the expected `Host`, WebSocket upgrade
  headers where applicable, and `X-OKR-Client-IP` from `$remote_addr`; see
  [deploy/nginx.conf](../deploy/nginx.conf) and
  [client-ip-trust-adr.md](client-ip-trust-adr.md).
- The SPA is designed for root-path hosting. `BASE_URL_PATH` is not read by the
  current web application; mounting it under a subpath without adding base-path
  support will break assets and API routes. Use a dedicated hostname or root
  path.

Hybrid local launcher: remote DB unreachable
--------------------------------------------

`scripts/windows/run_hybrid_app_local.bat` checks database connectivity before
startup. For a disposable local database it can fall back to SQLite:

- Path: `tmp/okr-local-dev.sqlite3`
- Toggle: `OKR_LOCAL_DB_FALLBACK=true|false` (**default `true` when unset**).
  Set `OKR_LOCAL_DB_FALLBACK=false` to make a failed remote-database connection
  stop startup instead of silently using SQLite. The launcher warns when it
  falls back; do not mistake the fallback for a healthy PostgreSQL target.
- Reset on launch: `OKR_LOCAL_DB_RESET=true|false` (default `false`)

If fallback is disabled and the database is unreachable, startup stops with an
error. This launcher is a local development path; SQLite is not a supported
production database. The application always uses direct PostgreSQL when
configured with a PostgreSQL URL; there is no HTTPS Supabase fallback path.

Local launcher logs are under `tmp/local-hybrid-logs/`.

Atlas does not show `Create Goal`
---------------------------------

On current SPA builds, `Manage Nodes` is available in Atlas even with no node
selected. If `Create Goal` is missing:

- Confirm you are on the current SPA hybrid stack started by
  `scripts/windows/run_hybrid_app_local.bat` rather than a stale browser tab.
- Fully reload the browser after pulling updates.
- Check `tmp/local-hybrid-logs/spa-web.err.log` and the backend logs for build
  or runtime errors.

PDF export fails
----------------

- With `PDF_METHOD=pdfshift`, set `PDFSHIFT_API_KEY` (config key:
  `pdfshift_api_key`) and restart the backend/worker.
- With `PDF_METHOD=chromium`, set `PDF_METHOD=chromium`, install the Playwright
  package, and ensure a Chromium binary is available through
  `OKR_CHROMIUM_EXECUTABLE_PATH` (or `chromium_executable_path`).
- Export jobs run on `backend-worker`. Confirm the worker is running and has the
  same PDF configuration as the API.
- If the renderer is unavailable, the UI offers HTML export. The PDF warning is
  logged at startup and does not block the rest of the application.

AI features unavailable
-----------------------

- External AI is disabled unless `ALLOW_EXTERNAL_AI=true`. Confirm that policy
  approval exists before enabling it.
- Run the provider check:

  ```bash
  python scripts/ai_provider_health_check.py --json
  ```

- For Gemini: set `AI_PROVIDER=gemini` and a valid `GEMINI_API_KEY`.
- For an OpenAI-compatible gateway or a self-hosted model: set
  `AI_PROVIDER=openai_compatible`, `AI_BASE_URL`, and `AI_MODEL`; `AI_API_KEY` is
  optional for gateways that need it.
- Confirm the endpoint is reachable from `backend-api` and `backend-worker`.
- AI analysis is advisory and only refreshes analysis fields. It does not apply
  or estimate KR outcome progress; progress is recorded only through check-ins
  and intentional edits.

CRUD save/update/delete errors in the UI
----------------------------------------

In the standard `spa-web` -> `spa-bff` -> `backend-api` topology:

- Verify `OKR_BACKEND_API_URL` resolves from `spa-bff` to `backend-api`.
- Verify `backend-api` is healthy at `/healthz`.
- Verify `OKR_BACKEND_SERVICE_TOKEN` matches between `spa-bff` and `backend-api`.
- If request signing is enforced, verify `OKR_BACKEND_SIGNING_SECRET` matches
  between `spa-bff` and `backend-api`; if a key rotation is in progress, verify
  the advertised key ID and previous-key overlap.
- Check `backend-api` logs for 403/400 details (authorization, validation, or
  signature failures).
- Do not enable local fallback writes. Restore backend connectivity and retry.

Login not working
-----------------

- The bootstrap administrator exists only when the database has no users. In
  production it uses `OKR_BOOTSTRAP_ADMIN_PASSWORD`; in explicit development it
  falls back to `admin` / `admin` only when no bootstrap password is configured.
- In production the bootstrap password is mandatory and subject to the strong
  password policy. An admin whose password was changed at bootstrap may still be
  required to change it on first login.
- Administrators can reset another user's password through user administration.
  If the only administrator is locked out, use a controlled database recovery
  procedure; do not bypass authentication in application code.
- Confirm the login request reaches `spa-bff` and `backend-api`, and check for
  throttling or lockout errors in the logs.

Migrations fail
---------------

- Ensure the configured database is reachable from the host or pod and the
  database URL is valid.
- The migration role needs DDL permissions. Separate migration and runtime
  roles when the provider supports it.
- If you see `permission denied to reassign objects`, ask a database
  administrator to correct object ownership. Keep the runtime application role
  least-privileged.
- API and worker run `init_database()` at startup, but a controlled release
  should run `uv run alembic upgrade head` explicitly before promotion.
- For release rollback, use the procedure in
  [migration-rollback-runbook.md](migration-rollback-runbook.md). Do not run an
  ad hoc downgrade against production.

Workspace runtime load fails with `Multiple classes found for path "User"`
-------------------------------------------------------------------------

- Cause: SQLModel mapper registry or class references became stale after a code
  hot-reload.
- Ensure all model imports use `src.models` (no bare `models` imports).
- Ensure relationships are lambda-resolved
  (`sa_relationship=relationship(lambda: ...)`) rather than relying on string
  class lookup.
- Run the existing guard test:

  ```bash
  python -m pytest tests/test_models_import_consistency.py -q
  ```

- Restart the affected process after pulling code if the error loop persists.

Checking logs for errors
------------------------

- Backend API:
  `docker compose -f deploy/docker/docker-compose.yml logs -f backend-api`
- Backend worker:
  `docker compose -f deploy/docker/docker-compose.yml logs -f backend-worker`
- BFF:
  `docker compose -f deploy/docker/docker-compose.yml logs -f spa-bff`
- Web:
  `docker compose -f deploy/docker/docker-compose.yml logs -f spa-web`
- Local launcher: `tmp/local-hybrid-logs/`

Look for structured error envelopes, `WARNING` messages about fallback or
degraded paths, `ERROR` tracebacks, and migration or database connection
failures. Worker pruning events are logged as `worker_prune_async_jobs` and
`worker_prune_audit_events`.

Database connection errors
--------------------------

- Verify the URL starts with `postgresql+psycopg://`.
- If using Supabase, verify the host is the transaction pooler
  (`*.pooler.supabase.com:6543`) and `sslmode=require` is present.
  `MaxClientsInSessionMode: max clients reached` usually means the URL is using
  session mode (`:5432`); switch to the transaction pooler.
- Keep supabase-specific strictness (`OKR_ALLOW_NON_SUPABASE_DB=false`) for
  Supabase, or set it to `true` for a non-Supabase dedicated database. Use the
  narrower override flags only for controlled exceptions:
  - `OKR_ALLOW_SUPABASE_SESSION_POOLER=1`
  - `OKR_ALLOW_SUPABASE_DIRECT_CONNECTION=1`
  - `OKR_ALLOW_SUPABASE_SUPERUSER=1`
- Confirm database passwords are URL-encoded and the runtime role is not the
  `postgres` superuser.

Timeouts on long interactions
-----------------------------

- The example Nginx configuration sets `proxy_read_timeout` and
  `proxy_send_timeout` to 3600 seconds. Match your reverse proxy timeouts to
  the longest legitimate AI/PDF request and keep backend request timeouts
  bounded.
