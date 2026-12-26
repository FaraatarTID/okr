# SPA Web (`spa-web`)

Documentation HQ: [README](../README.md)

Next.js frontend shell for Atlas migration.

Boundary ownership:
- Owns rendering, browser state, feature workflows, and generated API client
  consumption.
- Calls `spa-bff` through browser-facing session and backend proxy routes.
- Does not hold backend credentials, access the database, or implement backend
  authorization rules.
- Backend/domain changes belong in `backend_app/` or shared `src/` modules.

Current capabilities:
- Login and Atlas snapshot checks through the Next.js route proxy (`/api/backend/*` -> `spa-bff`).
- Focus Map hierarchy and Inspector detail rendering from snapshot contracts.
- Deep-link query support for `cycle`, `mode`, `sel`, `ft`, and `lens`.
- Initiative timer start/stop and `effort_ratio` editing in Inspector.
- Inspector editing of supported Goal/Objective/KR/Initiative fields via BFF (`PATCH /v1/nodes/{type}/{id}`); the current SPA has no lifecycle-state editor, so newly created Objectives and KRs remain `DRAFT`.
- Node CRUD for Goal/Objective/KR/Initiative create and delete paths via BFF.
- Guided Check-In flow (Review -> Check-Ins -> Plan) with experiment linkage/creation.
- Timeline mode with cycle-scoped Gantt visualization.
- AI Analysis for KRs (batch and per-KR); results are advisory and do not update KR progress.
- **Initiative effort ratio**: `effort_ratio` is an execution signal based on time and estimate; it never feeds KR, Objective, or Goal outcome scores.
- **Modal Inspector/Manage Nodes**: clicking entities in Focus Map opens Inspector or Manage Nodes as popup modals.

## API client layout

- `src/lib/api.ts` is a compatibility barrel for callers.
- Domain modules hold implementation:
  - `src/lib/api/auth.ts`
  - `src/lib/api/atlas.ts`
  - `src/lib/api/admin.ts`
  - `src/lib/api/ritual.ts`
- `src/lib/api/jobs.ts`
- shared helpers in `src/lib/api/http.ts`

Generated contract types are refreshed at repository scope with
`just generate-api`. The generated declarations are consumed as type-only
aliases; runtime requests still go through the BFF boundary.

## Runtime expectations

- `spa-bff` is reachable (default local origin: `http://127.0.0.1:3001`).
- `spa-bff` has valid internal backend credentials configured.

## Environment variables

- `BFF_PUBLIC_ORIGIN` (optional, default `http://127.0.0.1:3001`)
  - Used by server-side route handlers to proxy `/api/backend/*` and `/api/session/*` to BFF.

## Local development

Run from the repository root; `spa-web` is an npm workspace of the root:

```bash
npm ci
npm run dev --workspace spa-web
```

Open:
- `http://127.0.0.1:3000`

## Build

```bash
cd spa-web
npm run build
```

## Frontend tests

```bash
cd spa-web
npm test
```
