import type { BffConfig } from "./config.js";
import { firstHeaderValue } from "./http.js";
import {
  readSessionCredentialFromCookie,
  type SessionCredential,
} from "./session.js";

export function readSessionCredentialFromRequest(
  config: BffConfig,
  headers: Record<string, string | string[] | undefined>,
): SessionCredential | null {
  return readSessionCredentialFromCookie({
    cookieHeader: firstHeaderValue(headers.cookie),
    secret: config.sessionSecret,
  });
}
