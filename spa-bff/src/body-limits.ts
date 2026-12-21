/**
 * Request body ceilings, enforced by Fastify before a handler runs.
 *
 * Every JSON route this BFF proxies carries a small body: the backend schemas cap text
 * fields at 10 KB or less and lists at 200 entries, and the largest legitimate payload
 * (the team-coach `team_data` progress list) stays far below 1 MiB. So the default is
 * tight. The single exception is the operator database restore, which carries a whole
 * backup; it is disabled by default and blocked in production, so a large body there is
 * a non-production drill. The backend's own restore size check cannot bound this: it runs
 * after FastAPI has already parsed the whole body. This ceiling is the effective bound.
 */
export const DEFAULT_BODY_LIMIT_BYTES = 1024 * 1024;
export const DB_RESTORE_BODY_LIMIT_BYTES = 50 * 1024 * 1024;
export const DB_RESTORE_WILDCARD_PATH = "v1/admin/db-restore";
