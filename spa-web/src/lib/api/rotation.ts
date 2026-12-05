/**
 * The client half of the backend's password-rotation refusal.
 *
 * While `must_change_password` is set the backend answers every protected route with
 * `403 PASSWORD_CHANGE_REQUIRED`; only `/v1/auth/me` and `/v1/auth/change-password`
 * stay reachable. The shell already redirects from the session projection, but a call
 * can be refused after the shell has mounted (a stale projection, a rotation triggered
 * by an administrator). Without this module such a refusal surfaces as a generic
 * failure everywhere the request helper is used, so the panel is never reached.
 */

/** The code the backend sends; the SPA must not string-match error prose instead. */
export const PASSWORD_ROTATION_REQUIRED_CODE = "PASSWORD_CHANGE_REQUIRED";

/** The only route that may render while the flag is set. */
export const FORCED_PASSWORD_CHANGE_PATH = "/login";

export const FORCED_PASSWORD_CHANGE_PARAM = "change_password";

/**
 * Build the location a flagged user must be sent to, preserving where they were so
 * `return_to` can restore it once the password is changed.
 */
export function forcedPasswordChangeUrl(returnTo?: string): string {
  const params = new URLSearchParams({ [FORCED_PASSWORD_CHANGE_PARAM]: "1" });
  const safeReturnTo = returnTo && returnTo.startsWith("/") && !returnTo.startsWith("//");
  if (safeReturnTo) {
    params.set("return_to", returnTo);
  }
  return `${FORCED_PASSWORD_CHANGE_PATH}?${params.toString()}`;
}

/**
 * Read the rotation code out of a backend error body.
 *
 * The refusal is `{"detail": "PASSWORD_CHANGE_REQUIRED"}` today, and the repository also
 * uses `{"code": ...}` for structured refusals (`identity_exchange`); accepting both
 * shapes means changing that detail format does not silently drop the redirect.
 */
export function rotationRequiredFromPayload(payload: unknown): boolean {
  if (!payload || typeof payload !== "object") {
    return false;
  }
  const record = payload as Record<string, unknown>;
  for (const candidate of [record.detail, record.error_code, record.code]) {
    if (candidate === PASSWORD_ROTATION_REQUIRED_CODE) {
      return true;
    }
    if (candidate && typeof candidate === "object") {
      const nested = (candidate as Record<string, unknown>).code;
      if (nested === PASSWORD_ROTATION_REQUIRED_CODE) {
        return true;
      }
    }
  }
  return false;
}

/** A refusal no retry can fix: the account has to rotate its password first. */
export class PasswordRotationRequiredError extends Error {
  constructor(detail: string) {
    super(`Password change required: ${detail}`);
    this.name = "PasswordRotationRequiredError";
  }
}

/**
 * Send the browser to the panel with a full navigation, which also drops the in-flight
 * shell state: the account is not allowed to keep working on the current view.
 */
export function redirectToForcedPasswordChange(
  navigate?: (url: string) => void,
  currentLocation?: string,
): void {
  const from =
    currentLocation ??
    (typeof window === "undefined"
      ? undefined
      : `${window.location.pathname}${window.location.search}`);
  const go = navigate ?? ((url: string) => window.location.assign(url));
  go(forcedPasswordChangeUrl(from));
}
