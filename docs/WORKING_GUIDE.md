Documentation HQ: [README](../README.md)

Lifecycle: Canonical | Owner: Engineering | Last reviewed: 2026-12-26

# Working Guide

This is the orientation page for continuing work. It is intentionally short:
the current status and sequence belong in the authoritative plan, not in a
second copy that goes stale.

## Start here

1. [ADR-002: Pilot Validation Gates Further Engineering](ADR-002-pilot-validation-gates-engineering.md)
   — the active gate. Non-critical engineering is frozen until a completed
   pilot evidence record exists.
2. [REMAINING_ENGINEERING_PLAN.md](REMAINING_ENGINEERING_PLAN.md) — authoritative
   for current status, order, and acceptance tests. No pilot evidence record
   exists at the time of this review, so internal plan items are deferred.
3. [EXTERNAL_DECISIONS.md](EXTERNAL_DECISIONS.md) — the five open provider,
   owner, recovery-evidence, and real-data decisions. These are human decisions
   and are not satisfied by code or synthetic evidence.
4. [docs/pilots/README.md](pilots/README.md) and
   [OKR_PILOT_EVIDENCE_RECORD_TEMPLATE.md](templates/OKR_PILOT_EVIDENCE_RECORD_TEMPLATE.md)
   — the pilot evidence record that reopens engineering. No completed pilot
   record is currently listed.
5. [docs/architecture/ENTERPRISE_SAAS_ROADMAP.md](architecture/ENTERPRISE_SAAS_ROADMAP.md)
   — product intent and future sequencing. Execution is gated by ADR-002; a
   roadmap item is not authorized work merely because it is listed.

## Current posture

Last reviewed 2026-12-26:

- ADR-001 rejects shared-database multi-tenancy and PostgreSQL RLS. The
  supported model is one dedicated application environment and database per
  customer.
- Only direct PostgreSQL access is supported. The `supabase_api` HTTPS mode is
  removed; the user-facing product and runtime use the SPA/BFF/backend/worker
  path.
- The multi-tenant fleet, provisioning, and lifecycle automation was retired on
  2026-12-20. Do not revive those plans as a prerequisite for the current
  product.
- Database-registered sessions and fail-closed session enforcement exist. OIDC
  login is not wired end-to-end; the token verifier is a contract component,
  not a finished login flow.
- Provider-backed backup/restore, measured RPO/RTO, live rollback rehearsal,
  named owners, and real-data approval remain open. `just saas-evidence` is
  expected to fail closed until that external evidence exists.
- Repository-side checks are not production evidence. Quality gate exceptions
  are recorded in [QUALITY_GATE_BASELINE.md](QUALITY_GATE_BASELINE.md); there
  are currently no active exceptions.

## Working within the gate

- Fix security and correctness defects in the active release chain, emergency
  recovery, and defects that block a named pilot team recorded in its evidence
  record.
- Correct documentation and contracts that are factually wrong.
- Do not start broad refactors, new fleet/rollout automation, new evidence
  verifiers, or large new planning documents while ADR-002 is active.
- When an item's state matters, read the current code, tests, and plan rather
  than trusting a historical status table. The
  [DOCUMENTATION_LIFECYCLE.md](DOCUMENTATION_LIFECYCLE.md) registry records which
  documents are current, compatibility redirects, historical, or templates.
- Use the [architecture status ledger](architecture-status.md) only as historical
  evidence for the pre-SaaS packages; it is not current status.

## Local workflow and durable tooling notes

The canonical developer commands are in the [justfile](../justfile) and CI
workflows under `.github/workflows/`. Common checks include:

```bash
just install
just check
python scripts/check_docs_hq_links.py
python scripts/check_docs_measurements.py
```

Durable notes for local work:

- `uv` may need a writable cache path in a locked-down sandbox; set
  `UV_CACHE_DIR` inside the workspace if the default cache is denied. This is a
  local workaround, not a repository configuration convention.
- If pytest reports mass permission or temp-directory failures, pass an
  explicit writable `--basetemp` inside the workspace before treating the suite
  as broken.
- `spa-bff/src/allowlist.ts` is generated from the route policy and OpenAPI
  contract. Do not hand-edit it; regenerate with
  `python scripts/generate_bff_allowlist.py` and `just generate-api` when the
  API contract changes.
- Every tracked Markdown file needs a `Documentation HQ: [README](...)`
  backlink and resolvable relative links. `scripts/check_docs_hq_links.py`
  enforces those in pre-commit and CI. The pre-commit configuration also runs
  trailing-whitespace, final-newline, and mixed-line-ending hooks on Markdown
  and YAML; those hooks are separate from the link checker.
- Some sandboxes deny piped child-process stdio, which prevents Vitest workers
  and Next builds from starting locally. Treat hosted CI as authoritative for
  those commands in that environment; do not change repository configuration to
  work around a local sandbox restriction.
