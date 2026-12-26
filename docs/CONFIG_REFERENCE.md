Documentation HQ: [README](../README.md)

Documentation HQ: [README](../README.md)

Lifecycle: Operational | Owner: Platform/Operations | Last reviewed: 2026-12-26

Configuration reference

Overview

- The app reads configuration from environment variables.

Runtime environment

- `OKR_ENV` (alias `OKR_RUNTIME_ENV`) declares what the runtime is. It fails closed:
  only an explicit development name opts into relaxed behaviour.
  - Relaxed: `development`, `dev`, `local`, `test`, `testing`.
- The disposable demo seeder (`scripts/seed_dev_demo.py`) refuses to run unless
  `OKR_ENV` names a development environment. It used to deny-list a few
  production-ish names, which let unset, `prod`, `prd` and `qa` through.
- `OKR_ENV` and its alias `OKR_RUNTIME_ENV` are compared by what they mean, not by
  spelling: `test` alongside `dev` is not a conflict, because both are development.
  A pair that disagrees about the verdict - one development name and one anything
  else - resolves to production.
  - Everything else - unset, empty, `staging`, `prd`, `prerelease`, or anything
    unrecognised - is treated as **production**.
- In production the bootstrap administrator password is mandatory and must satisfy the
  strong password policy (`OKR_BOOTSTRAP_ADMIN_PASSWORD`); a placeholder or a weak value
  stops startup rather than falling back. The relaxed path, where the fallback `admin`
  exists, is reachable only through one of the development names above.
- `OKR_DEPLOYMENT_PROFILE=single_tenant_saas`, `saas` or `control_plane`, and
  `OKR_SAAS_MODE=true`, are production regardless of `OKR_ENV`: a customer-facing install
  must not be weaker than production because of an environment label.
- `OKR_ENFORCE_STRONG_PASSWORD_POLICY` defaults to the answer of that same question, so it
  is `true` in production and must be set explicitly to relax it.
- Every password is capped at **72 bytes**, in every environment, including the bootstrap
  password above. That is bcrypt's own input limit rather than a policy choice: it hashes
  at most 72 bytes and refuses a longer value instead of truncating it, so the cap is
  enforced even where the strong policy is relaxed. The limit counts bytes, not
  characters, so non-ASCII passwords reach it sooner - 36 Persian characters is already
  72 bytes. A longer password is refused when it is set rather than silently shortened,
  and `bcrypt` is pinned to `5.0.0`, which truncates nothing, so no stored hash can be of
  a truncated value.
  - The browser applies the same limit before submitting, from
    [`spa-web/src/lib/password-limit.ts`](../spa-web/src/lib/password-limit.ts), so the
    refusal does not cost anyone their typing to a round trip. It measures encoded length,
    because `maxLength` counts UTF-16 code units and a `maxLength={72}` would accept 72
    characters of a non-Latin script that encode to well over 72 bytes. The password
    inputs therefore carry no `maxLength`, and the check lives in code.
  - The login password is deliberately **not** capped in the browser, only at the server
    where it is verified. It is an existing credential under someone else's control, and
    refusing it client-side would lock out an account whose stored password predates this
    limit without ever asking the backend whether it is correct.

- Precedence is deliberate: `OKR_ENV` then `OKR_RUNTIME_ENV`, then `NODE_ENV`. An explicit
  `OKR_ENV=development` therefore beats `NODE_ENV=production`; the deployment profile and
  `OKR_SAAS_MODE` still override both. `tests/fixtures/runtime_env_verdicts.json` records
  every combination, and both the Python and BFF suites read it.
- `OKR_DEPLOYMENT_PROFILE=on_premise` is **not** forced to production. A single-host
  compose install is production only because `OKR_ENV` is unset; declaring
  `OKR_ENV=development` is the opt-out for a disposable local stack.
- Existing installs: an `admin` row whose stored password is one of the historical
  placeholders, or the old fallback `admin`, is rewritten to the configured bootstrap
  password at startup and flagged `must_change_password`. The stored hash is what
  triggers the rewrite; the flag it sets is enforced, so that administrator has to
  rotate the password before any other route answers (see `docs/ADMIN_GUIDE.md`).

Database

- Environment variables:
  - OKR_DATABASE_URL (recommended)
  - DATABASE_URL (optional alias)
  - Example:
    - `postgresql+psycopg://okr_app.PROJECT_REF:DB_PASSWORD@aws-0-REGION.pooler.supabase.com:6543/postgres?sslmode=require`
- Runtime validation behavior:
  - URL must start with `postgresql+psycopg://` (or `sqlite:///` for local/test only). Existing
    `postgresql+psycopg2://`, `postgresql://` and `postgres://` values are still accepted and rewritten to
    `postgresql+psycopg://` at startup, so a deployed `.env` does not need to change with the driver. Production
    validation requires an explicit driver (`+psycopg` or `+psycopg2`), not a bare `postgresql://`.
  - The driver is psycopg 3. Every engine is created with `prepare_threshold=None` so a transaction-mode pooler
    (PgBouncer) without prepared-statement support works; see `src/db_url.py`.
  - PostgreSQL URLs must include a host.
- Runtime DB URL strictness flags:
  - `OKR_ALLOW_NON_SUPABASE_DB` (code default: `1`; `deploy/docker/docker-compose.yml` passes `false` unless the variable is set)
    - `1`: relaxed compatibility mode (permits non-Supabase/non-pooler URLs; startup guards are softer).
    - `0`: strict Supabase validation mode (enforces pooler/role checks below).
  - `OKR_ALLOW_SUPABASE_SESSION_POOLER` (default: `0`)
    - Only relevant when strict mode is enabled.
    - `1` allows Supabase session pooler on `:5432`; otherwise runtime expects transaction pooler `:6543`.
  - `OKR_ALLOW_SUPABASE_DIRECT_CONNECTION` (default: `0`)
    - Only relevant when strict mode is enabled.
    - `1` allows direct/non-pooler Supabase hosts.
  - `OKR_ALLOW_SUPABASE_SUPERUSER` (default: `0`)
    - Only relevant when strict mode is enabled.
    - `1` permits `postgres*` usernames in DSN (not recommended for production).
- Production requirements (deployment policy, mandatory):
  - Each environment is dedicated to one customer and receives its own application deployment and database. Shared-database multi-tenancy and RLS-based tenant isolation are rejected by ADR-001.
  - The provider is selected externally; this repository does not make Supabase the only permitted PostgreSQL provider. Provider and owner decisions remain open in `docs/EXTERNAL_DECISIONS.md`.
  - **If Supabase is selected:** enforce strict runtime DB validation with `OKR_ALLOW_NON_SUPABASE_DB=0`, use the Supabase transaction pooler (`*.pooler.supabase.com:6543`) with `sslmode=require`, and use a dedicated least-privilege runtime DB user (for example `okr_app`; do not use `postgres` as the runtime user).
  - **If another dedicated PostgreSQL provider is selected, including Compose's bundled PostgreSQL:** set `OKR_ALLOW_NON_SUPABASE_DB=1` explicitly. The provider-name check cannot validate that provider, so database isolation, private networking, credentials, least-privilege roles, backup, and restore must be enforced operationally. The flag does not permit a shared database across customers.
  - Treat the selected provider's isolation and least-privilege checks as a release gate even if startup guards are temporarily relaxed.
- Pooling controls:
  - These flags are resolved via standard runtime config precedence (env first, then TOML config).
  - `OKR_DB_USE_NULL_POOL` (default: `1`, recommended for Supabase PgBouncer transaction mode)
  - If `OKR_DB_USE_NULL_POOL=0`, app-side SQLAlchemy pool sizing controls apply:
    - `OKR_DB_POOL_SIZE` (default: `5`)
    - `OKR_DB_MAX_OVERFLOW` (default: `5`)
    - `OKR_DB_POOL_TIMEOUT` (default: `30`)
    - `OKR_DB_POOL_RECYCLE` (default: `1800`)

SPA web and BFF

- Runtime variables:
  - `BFF_PORT` (default 3001) and `BFF_HOST`; `spa-web` listens on port 3000 in the provided stack.
  - `BFF_SESSION_SECRET`: required for any non-development BFF runtime, at least 32 characters, and not a placeholder or weak default. Local development may leave it unset, in which case the BFF generates a per-process random secret.
  - `BFF_COOKIE_SECURE`: `true` in production and behind TLS; production BFF startup rejects `false`.
  - `OKR_BACKEND_API_URL`: private backend URL used by the BFF (for example `http://backend-api:8100`). Production rejects loopback URLs for this service-to-service hop.
  - `OKR_BACKEND_SERVICE_TOKEN` and `OKR_BACKEND_SIGNING_SECRET`: distinct strong values shared with `backend-api`. Production BFF startup requires at least 24 and 32 characters respectively and rejects placeholders.
  - `OKR_BACKEND_SIGNING_KEY_ID` (optional): key ID sent as `x-okr-key-id`; if the backend advertises a key ID, callers must send the matching value or `previous`. See the rotation procedure in `DEPLOYMENT.md`.
  - `BFF_PUBLIC_ORIGIN` (web process): origin the web server uses for BFF session and API requests; in Compose this defaults to `http://spa-bff:3001`.
  - `BFF_RATE_LIMIT_WINDOW_SECONDS` (default 60), `BFF_RATE_LIMIT_LOGIN_MAX` (default 60, applies to `POST /session/login` and `POST /api/backend/v1/auth/login`), `BFF_RATE_LIMIT_SESSION_MAX` (default 600, applies to `/session/me` and `/session/logout`), `BFF_RATE_LIMIT_MAX_KEYS` (default 10000): a per-process flood backstop keyed by client address, answering 429 `RATE_LIMITED` with `Retry-After`. State is not shared across replicas, so with N replicas the effective ceiling is N times the configured value, and it resets on restart. The backend holds the authoritative limits (`OKR_BACKEND_RATE_LIMIT_*` and the login lockout). A zero or negative value fails startup.
  - CI includes quality gates in `.github/workflows/ci.yml`.

PDF generation

- Config-file keys (case-insensitive application config lookup):
  - `pdf_method`: `pdfshift` or `chromium`
  - `pdfshift_api_key`: required when `PDF_METHOD=pdfshift`
  - `chromium_executable_path`: optional executable path when `PDF_METHOD=chromium`
- Environment variables (take precedence over config-file values):
  - `PDF_METHOD` (alias `OKR_PDF_METHOD`)
  - `PDFSHIFT_API_KEY`
  - `OKR_CHROMIUM_EXECUTABLE_PATH` (alias `CHROMIUM_EXECUTABLE_PATH`)
- Behavior:
  - Supported modes: `pdfshift`, `chromium`.
  - `pdfshift` requires an API key; `chromium` requires Playwright and a Chromium runtime.
  - The default backend image does **not** contain Playwright (it is the `browser` dependency group, and the image installs `--no-dev`), and it never contained a Chromium binary, so `chromium` cannot render from it. Build with `--build-arg INSTALL_BROWSER_GROUP=true` to add the package, and provide a browser binary through `OKR_CHROMIUM_EXECUTABLE_PATH`.
  - Backend startup preflight reads the real method, key, and Playwright availability and logs a warning (`Runtime preflight (PDF renderer): ...`) when the renderer cannot work. PDF renderer findings do not stop backend boot, because HTML export remains possible; the config gate (`scripts/check_deploy_config.py --mode runtime`) still requires a valid PDF path by default.
  - Backend startup preflight checks the Playwright package, not that a browser binary exists or launches.
  - If the configured PDF renderer is unavailable or misconfigured, the UI falls back to HTML export.

AI integration

- Config keys:
  - AI_PROVIDER: `gemini` (default) or `openai_compatible`
  - ALLOW_EXTERNAL_AI: policy gate (`true`/`false`); default `false`
  - GEMINI_API_KEY: required when `AI_PROVIDER=gemini`
  - GEMINI_MODEL: optional override (default: `gemini-flash-latest`)
  - AI_BASE_URL: required when `AI_PROVIDER=openai_compatible`
  - AI_MODEL: required when `AI_PROVIDER=openai_compatible`
  - AI_API_KEY: optional token for OpenAI-compatible gateways
- AI_REQUEST_TIMEOUT_SECONDS: optional provider read timeout for OpenAI-compatible calls (default: `120`)
- AI_PROVIDER_ALLOWLIST: optional comma-separated allowlist for provider selection (default: `gemini,openai_compatible`)
- AI_GOVERNANCE_STRICT: when `true`, apply prompt minimization/redaction prior to provider call.
- AI_INCLUDE_GOVERNANCE_METADATA: when `true`, include `ai_governance` and `ai_provider` fields in AI JSON responses.
- AI_DATA_CLASSIFICATION: one of `public|internal|confidential` for governance metadata (`internal` by default).
- AI_MAX_PROMPT_CHARS: maximum prompt length after governance processing (default: `20000`).
- AI_MAX_PROVIDER_OUTPUT_BYTES: maximum serialized AI JSON payload size in bytes (default: `131072`).
- Environment fallback:
- AI_PROVIDER
  - OKR_AI_PROVIDER
  - GEMINI_API_KEY
  - VITE_GEMINI_API_KEY
  - GEMINI_MODEL
  - AI_BASE_URL
  - OPENAI_BASE_URL
  - OLLAMA_BASE_URL
  - AI_MODEL
  - OPENAI_MODEL
  - OLLAMA_MODEL
  - AI_API_KEY
  - OPENAI_API_KEY
  - AI_REQUEST_TIMEOUT_SECONDS
  - OPENAI_REQUEST_TIMEOUT_SECONDS
  - ALLOW_EXTERNAL_AI
  - OKR_ALLOW_EXTERNAL_AI
- Behavior:
  - If `ALLOW_EXTERNAL_AI=false`, outbound AI calls are blocked regardless of provider.
  - `AI_PROVIDER=openai_compatible` uses Chat Completions-style APIs, so self-hosted models can be used without Gemini.
  - Runtime preflight reports this policy as an informational status.

Runtime preflight policy

- Strict mode default:
  - `OKR_STRICT_RUNTIME_PREFLIGHT` is enabled by default.
  - Set `OKR_STRICT_RUNTIME_PREFLIGHT=0` only for temporary troubleshooting.
- Behavior:
  - Runtime validates PDF provider mode and key presence.
  - Runtime also validates backend production-safety wiring (backend URL/token/signing secret/distributed security backend).
  - Production requires `OKR_BOOTSTRAP_ADMIN_PASSWORD` and it must be strong (minimum 12 chars including upper/lowercase, number, symbol).
  - Production backend mode requires `OKR_BACKEND_SECURITY_STATE_BACKEND=database` for distributed nonce/rate-limit state.
  - When `spa-bff` proxies requests, the backend rate limiter keys per-user limiting on the application-private `x-okr-client-ip` header (requires a valid service token). `x-forwarded-for` and `x-real-ip` are not read. If the private header is absent the limiter falls back to the peer address, which degrades to an aggregate limit over the proxy rather than dropping the limit. See [client-ip-trust-adr.md](client-ip-trust-adr.md).
  - In strict mode, critical preflight errors stop app startup. PDF renderer findings are the exception: startup logs a warning and HTML export remains available.
  - Provider configuration issues are surfaced as warnings or errors depending on severity.

Backend API (recommended for scale)

- Deployment intent:
  - Corporate/self-hosted production should run a separate backend server tier (`backend-api` + `backend-worker`).
- Frontend-to-backend routing:
  - Source precedence: environment variables first, then TOML config files.
  - `OKR_BACKEND_API_URL`:
    - Example: `http://backend-api:8100`
  - `OKR_BACKEND_SERVICE_TOKEN`: Shared token for service-to-service auth.
  - `OKR_BACKEND_SIGNING_SECRET`: Shared HMAC signing secret for signed internal requests. In production it must differ from `OKR_BACKEND_SERVICE_TOKEN`: the token is sent as a header on every request and the signing secret never is, so one value for both lets anyone who observes the header forge signatures. Backend startup, BFF startup, the runtime preflight, and `scripts/check_deploy_config.py --mode runtime` all reject equal values (for example, generate each with `openssl rand -hex 32`). Development runtimes are not restricted. The signed payload is `METHOD`, `PATH`, `query:<hex>`, `context:<hex>`, `TIMESTAMP`, `NONCE`, `BODY_DIGEST`, then `session_id:<hex|->` and `session_actor:<hex|->` when a session is asserted. The query slot covers filters and scope parameters, so rewriting one on the hop invalidates the signature; the query is canonicalised by sorting its still-encoded pairs, which makes parameter order irrelevant without making either side re-encode it. The context slot covers the forwarded headers the backend enforces on but does not otherwise bind: `x-okr-client-ip` (the key for per-client rate limiting and the login lockout) and `x-okr-idempotency-key` (retry versus new request). Every name in that slot is emitted whether or not the request carries it, so dropping a signed header invalidates the signature as well as changing one. Both blocks are hex-encoded, so no header value or query can add a slot or a line. Changing the slot list is a payload change: the BFF and the backend must ship together.
  - `OKR_BACKEND_SIGNING_SECRET_PREVIOUS` (optional): previous signing secret, accepted during a rotation overlap window; remove after retirement.
  - `OKR_BACKEND_SIGNING_KEY_ID` (optional): advertised key ID; when set, callers must send `x-okr-key-id` and unknown IDs are rejected. Rotation runbook: `DEPLOYMENT.md`.
  - `OKR_ALLOW_LOCAL_MUTATION_FALLBACK` (required secure value: `false`): retained as a deployment-policy gate checked by the config gate; the runtime executes fail-closed.
  - `OKR_ALLOW_LOCAL_READ_FALLBACK` (required secure value: `false`): retained as a deployment-policy gate checked by the config gate; the runtime executes fail-closed.
  - `OKR_DATA_ACCESS_MODE`: only `database` (direct PostgreSQL access to the customer's dedicated database) is accepted. Any other value, including the removed `supabase_api`, stops startup with a preflight error.
  - `OKR_ENABLE_DIRECT_DB_RESTORE` (default: `false`): direct restore is disabled by default in non-production and blocked always in production runtime.
- Backend API runtime:
  - `OKR_BACKEND_HOST` (default: `127.0.0.1` in non-production, `0.0.0.0` in production; set explicitly for LAN/container access)
  - `OKR_BACKEND_PORT` (default: `8100`)
  - `OKR_BACKEND_ENFORCE_TOKEN` (default: `true`)
  - `OKR_BACKEND_ENFORCE_REQUEST_SIGNING` (default: `true` in production envs, otherwise `false`)
  - `OKR_BACKEND_SECURITY_STATE_BACKEND` (`database` in production by default, `memory` in non-production by default; supported values: `memory` (non-production only), `database`; `redis` was removed and is rejected at startup)
  - `OKR_BACKEND_SECURITY_STATE_CLEANUP_SECONDS` (default: `60`)
  - `OKR_BACKEND_REQUEST_SIGNING_WINDOW_SECONDS` (default: `300`)
  - `OKR_BACKEND_RATE_LIMIT_WINDOW_SECONDS` (default: `60`)
  - `OKR_BACKEND_RATE_LIMIT_MAX_REQUESTS` (default: `120`)
  - `OKR_BACKEND_PREAUTH_RATE_LIMIT_MAX_REQUESTS` (default: `60000`): a coarse bucket per socket peer that runs before the service-token and signature checks. Behind the BFF the peer is the BFF, so this is one shared flood guard for all users, not a per-user limit; a value that is too low locks every user out at once. The default is chosen, not measured.
  - Job quota controls:
    - `OKR_BACKEND_JOB_USER_WINDOW_SECONDS` (default: `60`)
    - `OKR_BACKEND_JOB_USER_MAX_REQUESTS` (default: `8`)
    - `OKR_BACKEND_JOB_USER_DAILY_MAX_REQUESTS` (default: `200`)
    - `OKR_BACKEND_JOB_USER_PENDING_MAX_REQUESTS` (default: `3`; max active `pending`/`running` jobs per user)
    - `OKR_BACKEND_JOB_TEAM_WINDOW_SECONDS` (default: `60`)
    - `OKR_BACKEND_JOB_TEAM_MAX_REQUESTS` (default: `60`)
    - `OKR_BACKEND_JOB_TEAM_DAILY_MAX_REQUESTS` (default: `1200`)
    - `OKR_BACKEND_JOB_TEAM_PENDING_MAX_REQUESTS` (default: `40`; max active `pending`/`running` jobs per team)
    - `OKR_BACKEND_JOB_BACKOFF_BASE_SECONDS` (default: `3`; minimum spacing between new submissions per actor; set `0` to disable)
  - Backend worker runtime:
  - `OKR_BACKEND_WORKER_POLL_SECONDS` (default: `2`)
  - `OKR_BACKEND_JOB_RETENTION_DAYS` (default: `14`; terminal async job retention before prune)
  - `OKR_BACKEND_AUDIT_RETENTION_DAYS` (default: `365`; `audit_event` retention before prune)
  - `OKR_BACKEND_JOB_PRUNE_INTERVAL_SECONDS` (default: `300`; worker prune cadence)
  - `OKR_BACKEND_JOB_PRUNE_BATCH_SIZE` (default: `200`; max rows removed per prune pass)
  - Built-in resiliency guards (non-configurable):
    - Job `max_attempts` is normalized and hard-capped in persistence.
    - Malformed/non-retryable payload failures are marked terminal (no infinite requeue).
    - Worker loop catches generic iteration errors to avoid queue poison-pill stalls.
- Notes:
  - With `OKR_BACKEND_API_URL` set for the BFF, frontend read/write flows (node CRUD, timer, users/cycles/teams, Learning Loop writes, alignments, work-log deletes, Atlas/leadership reads) and heavy AI/PDF workflows run through backend services. The browser reaches them through `spa-bff`, not directly.
  - `OKR_BACKEND_PROXY_MUTATIONS` and `OKR_BACKEND_PROXY_READS` were removed (the in-process Python HTTP proxy layer no longer exists); if still present in an environment file they are ignored.
  - Job submit endpoint (`POST /v1/jobs`) supports idempotency via `X-OKR-Idempotency-Key`.
  - Quota/backoff rejections return deterministic `429` payloads with `detail.error_code`, `detail.retry_after_seconds`, and `Retry-After` header.
  - Job submit accepted/rejected events are written to DB-backed `audit_event` and structured logs for usage reporting and incident review. If the database audit sink is unavailable, the event remains in the structured stream and the failure is logged; there is no file fallback.
  - `OKR_BACKEND_SECURITY_STATE_BACKEND=database` stores request-signing nonces and backend API rate-limit counters in shared DB tables (`backend_request_nonce`, `backend_rate_limit_counter`, created by the `backend_security_state_tables` Alembic migration; the backend does not create them at runtime) so controls are consistent across replicas.
  - Database security convention: database credentials, private network boundaries, and ordinary application authorization are the primary production controls. Any existing row-level security (RLS) policies are defense-in-depth for the dedicated database, not a shared-database tenant-isolation mechanism; do not introduce tenant-discriminator/RLS architecture.
  - If proxied backend transport fails, runtime behavior is fail-closed (local read/mutation fallback execution is disabled).
  - Direct DB restore is opt-in in non-production (`OKR_ENABLE_DIRECT_DB_RESTORE=true`) and is always blocked in production runtime. See `docs/OPS_READINESS_AND_RECOVERY_GUIDE.md`.
  - In the provided Docker Compose profile, backend API is bound to `127.0.0.1` by default for reduced exposure.

Recommended deployment profiles

- Local/service stack: `spa-web`, `spa-bff`, `backend-api`, `backend-worker`, and PostgreSQL.
- PDF: default `PDF_METHOD=pdfshift` with `PDFSHIFT_API_KEY`; or `PDF_METHOD=chromium` with Playwright and a Chromium binary. A missing PDF renderer is a startup warning and HTML fallback, but the runtime config gate still requires a valid path.
- AI: external AI stays blocked unless `ALLOW_EXTERNAL_AI=true` and an approved provider is configured (`AI_PROVIDER=gemini` or `openai_compatible`). `AI_PROVIDER=openai_compatible` also requires `AI_BASE_URL` and `AI_MODEL`.
- `OKR_STRICT_RUNTIME_PREFLIGHT` defaults to strict (recommended).
- Compose's bundled PostgreSQL needs `OKR_ALLOW_NON_SUPABASE_DB=1`; a Supabase deployment uses `0` and the transaction-pooler URL.
- Deploy all four application services together for the supported SPA stack. Keep the database and backend services private.

Release governance (CI)

- Branches should require passing CI checks before merge:
  - Docs HQ link check
  - Deploy config template gate
  - Quality baseline expiry gate (`scripts/check_quality_gate_baseline.py`)
  - Repo-critical lint gate (Ruff `E9,F63,F7,F82` across `backend_app`, `scripts`, `tests`)
  - Expanded mypy gate (`scripts`, `backend_app` runtime-core modules)
  - RBAC regression gate
  - Session-state governance gate
  - Full pytest suite
  - Playwright happy-path e2e (`Login -> Focus Map -> Start Timer`)
- Time-boxed baseline policy:
  - Temporary quality-scope exceptions are tracked in `docs/QUALITY_GATE_BASELINE.md`.
  - Expiry enforcement runs in CI/pre-commit via `scripts/check_quality_gate_baseline.py`.
- OKR governance policy artifacts:
  - Strategic-change vs BAU boundary policy: `docs/OKR_BAU_BOUNDARY_GUIDE.md`.
  - BAU release decision log template: `docs/templates/OKR_BAU_RELEASE_LOG_TEMPLATE.md`.
- Before production release, run runtime config gate workflow:
  - GitHub Actions workflow: `.github/workflows/release-runtime-gate.yml` (`workflow_dispatch`)
  - Required repository/environment secrets:
    - `OKR_RUNTIME_ENV_DOTENV` (runtime `.env` content)
  - Gate command executed by workflow:
    - `python scripts/check_deploy_config.py --mode runtime --env-file /tmp/okr-runtime-gate/runtime.env`

Evidence attestation

- Every release-evidence verifier fails closed unless the attestation signature is
  checked against configured key material. An unverifiable attestation is rejected,
  never downgraded to a warning.
- `provider-signed` uses HMAC-SHA256:
  - `OKR_SAAS_ATTESTATION_SECRET` (required whenever the algorithm is `provider-signed`)
  - Signature format: `hmac-sha256:` followed by 64 hex characters.
  - The signed payload is the canonical JSON of the evidence with `attestation`
    removed, so the signature binds the evidence content rather than merely
    accompanying a digest that was recomputed from the same file.
- `ed25519` and `rsa-pss-sha256` are verified against a PEM public key:
  - `OKR_SAAS_ATTESTATION_PUBLIC_KEY_PEM` (inline PEM), or
  - `OKR_SAAS_ATTESTATION_PUBLIC_KEY_PATH` (path to a PEM file)
  - Signature format: `<algorithm>:` followed by the base64 signature.
- Consumers: `scripts/verify_recovery_evidence.py` and
  `scripts/check_saas_phase1_evidence.py`. Both share
  `scripts/attestation_verification.py`, which holds the single definition of the
  canonical payload and of the constant-time comparison.
  `scripts/verify_rollback_evidence.py` is **not** a consumer any more: its
  attestation check was removed because rollback trust comes from Cosign keyless
  verification, not a shared secret (see "Release and rollback evidence producers"
  below).
- The two conventions differ deliberately. `scripts/check_saas_phase1_evidence.py`
  signs the attestation object itself, because it cross-checks the structured
  evidence against the attestation field by field, so signing the attestation binds
  every attested value. `scripts/verify_recovery_evidence.py` signs the evidence
  object instead, because there the attestation is only a pointer to the content
  being attested.

Release and rollback evidence producers

- The release manifest is **deliberately unsigned and needs no secret**. Until
  2026-09-21 the pipeline signed it with `OKR_RELEASE_MANIFEST_ATTESTATION_SECRET` and
  refused to publish when that secret was absent. That signature was removed because
  it bought little:
  - The digest list the signature covered is already bound to Cosign keyless
    signatures. `.github/workflows/rollback-production.yml` verifies every
    `image@digest` against the OIDC identity of `publish-ghcr.yml` on `main`, and
    `scripts/verify_rollback_evidence.py` cross-checks each verified reference against
    the manifest. That is asymmetric, externally verifiable, and needs no secret to be
    shared or rotated.
  - The record-level signature was worse than redundant: one workflow run signed the
    record and then verified its own signature with the same key
    (`rollback-production.yml`), so it could not distinguish an honest record from a
    forgery produced by that run.
  - `scripts/attest_evidence.py` was deleted with it, since nothing else used it. The
    retired secret is no longer required by any workflow and is no longer declared in
    `docs/deploy/required-secrets.json`.
- `scripts/create_release_manifest.py` still validates that every fragment names the
  expected image, carries the expected commit SHA tag, and has a well-formed registry
  digest. Removing the signature removed none of that validation.
- `OKR_SAAS_ATTESTATION_SECRET` is a **different** secret and remains in use. It signs
  provider attestations — the Phase 1 evidence bundle and the recovery evidence
  contract — where the facts being attested belong to an external party rather than to
  this repository's own build. Only the provider-facing attestation key remains in
  use.
- The production rollback evidence contract is split across two workflows because its
  two halves become true at different times:
  - `.github/workflows/rollback-production.yml` validates the pre-deployment approval
    (`--approval`): the restored release, its verified Cosign references, and a named
    operator approval. It rejects any record that already claims an execution, because
    nothing has been deployed yet when it runs.
  - `.github/workflows/rollback-execution-verification.yml` validates the completed
    execution (`--record`) after the provider deployment action. Its execution outcome
    is supplied by the operator, so the contract records what it was given rather than
    proving the deployment independently — and because it is operator-supplied and
    unverifiable by construction, it is validated for shape only rather than being
    signed.

Admin bootstrap

- On first run (empty DB), an admin user is created:
  - username: `admin`
  - password:
    - production: `OKR_BOOTSTRAP_ADMIN_PASSWORD` (required; minimum 12 chars including upper/lowercase, number, symbol)
    - non-production: `OKR_BOOTSTRAP_ADMIN_PASSWORD` if set; otherwise `admin` for local/dev convenience
- The initial admin is forced to change password on first login.
- `OKR_BOOTSTRAP_ADMIN_PASSWORD` is read from environment variables at runtime.

Authentication policy controls

- `OKR_ENFORCE_STRONG_PASSWORD_POLICY`
  - default: enabled in production, disabled in non-production
  - when enabled, create/reset password requests must be at least 12 characters and include uppercase, lowercase, number, and symbol
  - this policy is enforced in both backend API request validation and CRUD mutation paths
- `OKR_AUTH_ALLOW_THROTTLE_FAIL_OPEN`
  - default: disabled in production, enabled in non-production
  - in production, fail-open is forcibly disabled even if the variable is set
  - auth-throttle operational failures return temporary auth unavailability (`AUTH_TEMP_UNAVAILABLE`) instead of bypassing throttle checks

Logging & health

- HTTP health check: GET /healthz
- Logs: backend-api stdout/stderr (container logs or service logs)
- Audit trail:
  - Primary: `audit_event` table (`actor`, `action`, `entity`, `result`, `details_json`, `created_at`, correlation/request ids).
  - Worker-driven retention: `OKR_BACKEND_AUDIT_RETENTION_DAYS` (default `365`).
