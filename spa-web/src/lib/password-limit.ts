/**
 * The byte limit a password must fit in before the backend will hash it.
 *
 * The backend hashes with bcrypt, which takes at most 72 bytes and refuses anything
 * longer. That limit is in **bytes**, and the browser's usual `maxLength` attribute
 * cannot express it: `maxLength` counts UTF-16 code units, so `maxLength={72}` accepts 72
 * characters of a non-Latin script that encode to well over 72 bytes. The request would
 * pass the client check and be refused by the server, which is exactly the round trip
 * this module exists to avoid.
 *
 * So the limit is checked here, on encoded length, and `maxLength` is deliberately not
 * set on the password inputs: a character cap there would either reject usable passwords
 * or let unusable ones through.
 */
export const PASSWORD_MAX_BYTES = 72;

/** UTF-8 length of a string, which is what the backend hashes and limits. */
export function passwordByteLength(password: string): number {
  return new TextEncoder().encode(password).length;
}

/** True when the backend would refuse this password for exceeding the byte limit. */
export function passwordExceedsLimit(password: string): boolean {
  return passwordByteLength(password) > PASSWORD_MAX_BYTES;
}

/**
 * A message explaining why the password is refused, or `null` when it is acceptable.
 *
 * It names both counts because a byte count alone is not actionable - someone who typed
 * 40 characters and is told the limit is 72 reasonably concludes the message is wrong.
 * The non-ASCII note is conditional so an all-ASCII password, where the two counts agree,
 * is not given a confusing explanation.
 */
export function passwordLimitMessage(password: string): string | null {
  if (!passwordExceedsLimit(password)) {
    return null;
  }
  const characters = [...password].length;
  const bytes = passwordByteLength(password);
  const detail =
    characters === bytes
      ? `this one is ${characters} characters and ${bytes} bytes`
      : `this one is ${characters} characters and ${bytes} bytes; characters outside ASCII use more than one byte each`;
  return `Password must be at most ${PASSWORD_MAX_BYTES} bytes (${detail}).`;
}
