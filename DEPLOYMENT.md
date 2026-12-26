Documentation HQ: [README](README.md)

# Deployment Guide

Lifecycle: Operational | Owner: Platform/Operations | Last reviewed: 2026-12-26

This is the entry point for deploying the OKR application. It describes the
supported runtime, required configuration, release sequence, and security
rotation procedure. Configuration keys are listed in
[CONFIG_REFERENCE.md](docs/CONFIG_REFERENCE.md).

The repository contracts in this guide are not approval to onboard real customer
data. Provider selection, named owners, measured backup/restore evidence, and
real-data approval are still open in
[EXTERNAL_DECISIONS.md](docs/EXTERNAL_DECISIONS.md) and
[ADR-002](docs/ADR-002-pilot-validation-gates-engineering.md).

## Supported deployment model

- **One organisation, one application environment, one dedicated database.**
  Application environments and databases are not shared between customers.
  Shared-database multi-tenancy and PostgreSQL row-level security are rejected
  by [ADR-001](docs/ADR-001-multitenant-data-access-boundary.md).
- **Direct database access only.** `OKR_DATA_ACCESS_MODE=database` is the only
  supported data-access mode. The retired `supabase_api` HTTPS mode, Streamlit
  entry point, and Redis application-state path are not deployment options.
- **Separate runtime services.** The browser uses `spa-web` and `spa-bff`; all
  reads, writes, authentication, and jobs go through `spa-bff` to `backend-api`
  and the database. `backend-worker` owns asynchronous jobs. If `backend-api`
  is unavailable, the browser-facing stack fails closed rather than executing
  local fallback writes.
- **Schema is migration-owned.** Alembic is the schema authority. Both
  `backend-api` and `backend-worker` run `init_database()` at startup, which
  applies pending migrations and then the schema guard. A controlled release
  should also run `uv run alembic upgrade head` explicitly before promotion.
- **Managed single-tenant service is separate from on-premise use.** The
  on-premise deployment does not require any control plane, hosted billing, or
  provider-specific management service. Provider-backed operations for the
  managed service are described in
  [docs/saas/prerelease-runbook.md](docs/saas/prerelease-runbook.md).

## Deployment paths

| Path | Use it for | Entry point |
| --- | --- | --- |
| Local development | Disposable data, tests, and UI work. Never use for real users. | [README disposable local stack](README.md#quickstart-disposable-local-stack) or [local processes](README.md#quickstart-local-processes) |
| Self-hosted single organisation | A trial or production deployment on your own hosts with a dedicated PostgreSQL database. | This guide and the [README self-hosted quickstart](README.md#quickstart-self-hosted-docker-compose) |
| Managed single-tenant service | One dedicated application environment and database per customer, operated by the service provider. | [Prerelease runbook](docs/saas/prerelease-runbook.md), [release go/no-go checklist](docs/saas/release-go-no-go-checklist.md), and [provider evidence handoff](docs/saas/hamravesh-darkube-evidence-handoff.md) |
| Kubernetes | Partial manifests for backend services exist, but a provider-specific ingress, storage, secret, and recovery topology is not selected. | Treat `deploy/k8s` as an input, not an approved end-to-end deployment. |

The repository does not include a complete production setup for every
provider. An environment must satisfy the application contracts in this guide
and the operational gates in
[OPS_READINESS_AND_RECOVERY_GUIDE.md](docs/OPS_READINESS_AND_RECOVERY_GUIDE.md).

## Services, ports, and exposure

| Service | Default port | Health check | Exposure |
| --- | --- | --- | --- |
| `spa-web` | 3000 | `/api/healthz` (`/` is the UI entry page) | Browser-facing entry point behind TLS reverse proxy |
| `spa-bff` | 3001 | `/healthz` | Browser-facing session and API boundary; reachable only through the approved edge/topology |
| `backend-api` | 8100 | `/healthz` | Private; reachable only by `spa-bff` and approved operations |
| `backend-worker` | none | Process health and job queue state | Private; no inbound HTTP listener |
| PostgreSQL | 5432 | Database readiness | Private; reachable only by API, worker, and approved operations |

In the Compose stack the host publications default to `127.0.0.1` and the
database is also published on `127.0.0.1:15432` for local administration. That
is a development convenience. Do not expose PostgreSQL, `backend-api`, or
`backend-worker` on a public interface. The example
[deploy/nginx.conf](deploy/nginx.conf) is an HTTP template and
`deploy/nginx.okr.mycompany.com.conf` illustrates TLS termination; both set the
trusted client-IP header. Keep the reverse-proxy, trusted-hop, and service-network
configuration aligned with
[client-ip-trust-adr.md](docs/client-ip-trust-adr.md); do not add an
unreviewed proxy hop.

## Runtime prerequisites

The contract versions are in [deploy/runtime-matrix.json](deploy/runtime-matrix.json):

- Python 3.11 for the backend and worker
- Node.js 22 for the web and BFF services
- PostgreSQL 16
- Docker and Compose for the example self-hosted path
- A dedicated PostgreSQL role with DDL rights for migrations, plus a
  least-privilege runtime role if your database provider supports role
  separation

The container images are built from the repository. Do not build or publish an
image with embedded environment files or secrets.

## Configuration

Start from [deploy/docker/.env.example](deploy/docker/.env.example) and replace
all placeholders. The example is a template, not a runnable configuration.
[CONFIG_REFERENCE.md](docs/CONFIG_REFERENCE.md) is the complete key reference.

### Non-negotiable settings

| Setting | Requirement |
| --- | --- |
| `OKR_ENV` | Leave unset or set an explicit production value for real deployments. Unset, empty, or unrecognised values fail closed to production. Use development names only for disposable environments. |
| `OKR_DATA_ACCESS_MODE` | `database` |
| `OKR_DATABASE_URL` | `postgresql+psycopg://...` for the dedicated database; URL-encode special password characters |
| `OKR_POSTGRES_PASSWORD` | Strong, unique database password when using Compose's bundled PostgreSQL; set it before the first initialisation |
| `OKR_BACKEND_API_URL` | Private URL of `backend-api`, for example `http://backend-api:8100` |
| `OKR_BACKEND_SERVICE_TOKEN` | Strong random value shared only by `spa-bff`, `backend-api`, and approved operators |
| `OKR_BACKEND_SIGNING_SECRET` | Strong random value, distinct from the service token |
| `BFF_SESSION_SECRET` | Strong random value of at least 32 characters |
| `BFF_COOKIE_SECURE` | `true` for any TLS deployment |
| `OKR_BOOTSTRAP_ADMIN_PASSWORD` | Strong initial admin password; production does not fall back to a default |
| `PDFSHIFT_API_KEY` | Required by the default `PDF_METHOD=pdfshift`; alternatively configure Chromium PDF rendering |
| `ALLOW_EXTERNAL_AI` | Stays `false` unless the organisation has explicitly approved an external AI provider |

Generate independent secrets, for example with
`python -c "import secrets; print(secrets.token_hex(32))"` (PowerShell:
`py -c "import secrets; print(secrets.token_hex(32))"`). Do not reuse the
service token as a signing key, session secret, or database password.

### Database URL and provider validation

The runtime has a provider-safety check: unless explicitly relaxed, it expects
a Supabase transaction-pooler URL. Choose one of these supported cases:

1. **Supabase dedicated PostgreSQL.** Use the transaction-pooler connection
   string with `:6543` and `sslmode=require`, a least-privilege application
   role, and leave `OKR_ALLOW_NON_SUPABASE_DB=false`.
2. **Another dedicated PostgreSQL, including Compose's bundled `postgres`
   service.** Set `OKR_ALLOW_NON_SUPABASE_DB=true` in the Compose environment.
   This is required because the bundled hostname `postgres` is not a Supabase
   pooler; otherwise backend startup rejects the database URL. The flag relaxes
   provider-name validation only. It does not permit shared-database tenancy or
   remove the isolation requirements in ADR-001.

Do not point an application environment at another environment's database.
[ADR-001](docs/ADR-001-multitenant-data-access-boundary.md) makes the dedicated
database the isolation boundary.

### PDF and AI

`PDF_METHOD=pdfshift` is the default. Set `PDFSHIFT_API_KEY` to a valid key.
`PDF_METHOD=chromium` requires the Playwright package and a Chromium binary. The
default backend image does not include either the browser dependency group or a
Chromium binary; build with `--build-arg INSTALL_BROWSER_GROUP=true` and provide
a browser binary through `OKR_CHROMIUM_EXECUTABLE_PATH` if you choose Chromium.
A PDF renderer problem is logged at startup and HTML export remains available;
it is not a reason to leave the rest of the deployment unsecured.

External AI is disabled by default. If it is approved, follow
[AI_FEATURES_GUIDE.md](docs/AI_FEATURES_GUIDE.md) and the provider safety
checks in [CONFIG_REFERENCE.md](docs/CONFIG_REFERENCE.md).

## Self-hosted Compose

The examples below are the controlled on-premise path. They are suitable for a
trial after you replace every secret and choose a dedicated database. Production
use still requires the external decisions and recovery evidence described in
[EXTERNAL_DECISIONS.md](docs/EXTERNAL_DECISIONS.md).

1. Copy the template and edit it:

   ```bash
   cp deploy/docker/.env.example deploy/docker/.env
   ```

   On PowerShell, use
   `Copy-Item deploy/docker/.env.example deploy/docker/.env`.

2. Set the required values from the previous section. For the bundled
   PostgreSQL service, set `OKR_POSTGRES_PASSWORD`, build a matching
   `OKR_DATABASE_URL`, and set `OKR_ALLOW_NON_SUPABASE_DB=true`.

3. Validate the runtime configuration before starting services:

   ```bash
   uv run python scripts/check_deploy_config.py --mode runtime --env-file deploy/docker/.env
   ```

   A provider warning about the local, non-Supabase database is expected when
   using the bundled PostgreSQL service.

4. Start the database when using the bundled PostgreSQL service, then start the
   application services and check readiness:

   ```bash
   docker compose -f deploy/docker/docker-compose.yml up -d postgres
   just start
   just health
   ```

   Skip the first command for an external database. `just start` starts only
   `backend-api`, `backend-worker`, `spa-bff`, and `spa-web`; it does not start
   the `postgres` service. The configured database must already be running and
   reachable.

5. Open the web endpoint, sign in with the configured bootstrap administrator,
   and confirm a read and a write succeed through `spa-bff`. Stop the stack with
   `just stop`.

The Compose stack is defined in
[deploy/docker/docker-compose.yml](deploy/docker/docker-compose.yml). Nginx
examples live in `deploy/nginx.conf` and
`deploy/nginx.okr.mycompany.com.conf`. They assume a root-path deployment; a
subpath deployment needs proxy rewrite work and is not a supported default.
Reverse-proxy and subpath troubleshooting is in
[TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md).

## Database, migrations, and recovery

- Keep one controlled migration actor. Run `uv run alembic upgrade head` as a
  release step before promoting new API/worker images. Startup migrations are a
  safety net, not a substitute for a release step when multiple replicas can
  start together.
- Take a provider-supported backup before a migration or image change. The
  local export/import endpoints (`GET /v1/admin/db-backup` and
  `POST /v1/admin/db-restore`) are administrative helpers, not a production
  backup policy. Direct restore is always blocked in production runtime; it is
  available only in a non-production drill with
  `OKR_ENABLE_DIRECT_DB_RESTORE=true`.
- Application rollback uses immutable, previously verified image digests. Do
  not rebuild or retag an old release. Schema changes must remain compatible
  with the rollback window.
- Production provider backup/restore, measured RPO/RTO, restore drills, and
  rollback evidence are tracked in
  [migration-rollback-runbook.md](docs/migration-rollback-runbook.md) and
  [OPS_READINESS_AND_RECOVERY_GUIDE.md](docs/OPS_READINESS_AND_RECOVERY_GUIDE.md).
  Those gates are intentionally fail-closed until a named owner supplies
  provider evidence.

## Release sequence

1. Merge only after the repository quality gates pass (see
   [QUALITY_GATE_BASELINE.md](docs/QUALITY_GATE_BASELINE.md) and CI).
2. Build immutable images for `backend-api`, `backend-worker`, `spa-bff`, and
   `spa-web`, then publish and sign them with the release workflow. The
   published digest is the release identity.
3. Deploy the same digests to prerelease/staging and verify health,
   authenticated reads and writes, and the runtime evidence required by the
   [go/no-go checklist](docs/saas/release-go-no-go-checklist.md).
4. For a managed release, use
   [promote-production.yml](.github/workflows/promote-production.yml). It
   verifies staging evidence, image signatures, and the release manifest before
   production promotion. The exact procedure, ownership, and evidence contract
   are in the [prerelease runbook](docs/saas/prerelease-runbook.md).
5. Before rollout, confirm provider backups, rollback digests, and the
   migration compatibility window. After rollout, verify `/healthz`, the
   database revision, and a read/write smoke check.

The provider topology, ingress, backup schedule, and named owners are not
inferred by these workflows. They remain external decisions. See
[EXTERNAL_DECISIONS.md](docs/EXTERNAL_DECISIONS.md).

## Security operations

### Service-to-backend boundary

The BFF is the only browser-facing caller of `backend-api`. It carries the
service token and, when signing is enforced, HMAC-SHA256 request signatures.
The backend verifies the timestamp window, nonce replay, key ID, and signature.
The service token and signing secret must be different. Security-state storage
is database-backed outside local development; an unavailable security-state
store fails closed rather than falling back to process memory. See
[bff-security-review.md](docs/bff-security-review.md) and
[bff-boundary-adr.md](docs/bff-boundary-adr.md).

### Signing-key rotation

The signed request covers the method, path, query, timestamp, nonce, body, and
actor context. The backend accepts the current key and, during an overlap
window, a previous key. The BFF signs with its configured key.

1. Generate a new signing secret. Keep the current one as
   `OKR_BACKEND_SIGNING_SECRET_PREVIOUS` and set the new value as
   `OKR_BACKEND_SIGNING_SECRET` on `backend-api`.
2. Restart `backend-api` and verify `/healthz` and an authenticated read. Do not
   change `spa-bff` yet: it should still sign with the old key, which backend
   now accepts through the previous-key slot.
3. Change `OKR_BACKEND_SIGNING_SECRET` on `spa-bff` to the new key. Restart it
   and verify a read and a write. Requests signed with the old key must now be
   accepted only through the overlap slot.
4. Keep the previous key for at least 24 hours, then remove
   `OKR_BACKEND_SIGNING_SECRET_PREVIOUS` from `backend-api` and restart it.
   Confirm that an old-key signature is rejected.
5. Retire the old key from the secret store and record the rotation, owners,
   and verification result.

If a deployment advertises `OKR_BACKEND_SIGNING_KEY_ID`, callers must send the
matching `x-okr-key-id`; unknown IDs are rejected. The literal `previous` value
forces verification against the previous-key secret. Change a key ID only as a
separate, planned step after callers are updated. See
[signing-key rotation tests](tests/test_signing_key_rotation.py) for the
contract.

Rotate the service token, BFF session secret, database password, PDF key, and
external AI credentials on the same principle: overlap where the protocol
supports it, verify a read and a write, then retire the old value. Rotate a
credential immediately if it may have leaked and invalidate affected sessions.

## Related documents

- [CONFIG_REFERENCE.md](docs/CONFIG_REFERENCE.md) — complete environment and
  security-key reference
- [TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md) — startup, login, migration,
  proxy, and PDF diagnostics
- [OBSERVABILITY_AND_RUNBOOKS.md](docs/OBSERVABILITY_AND_RUNBOOKS.md) — health
  signals, alert rules, and incident runbooks
- [OPS_READINESS_AND_RECOVERY_GUIDE.md](docs/OPS_READINESS_AND_RECOVERY_GUIDE.md)
  — retention, growth, backup, and non-production restore drills
- [migration-rollback-runbook.md](docs/migration-rollback-runbook.md) — release
  rollback and recovery evidence requirements
- [architecture/ARCHITECTURE.md](docs/architecture/ARCHITECTURE.md) — runtime
  boundaries and data flow
- [EXTERNAL_DECISIONS.md](docs/EXTERNAL_DECISIONS.md) — open provider, owner,
  and approval decisions
