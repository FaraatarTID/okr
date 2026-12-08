import { describe, expect, it } from "vitest";

import {
  PASSWORD_MAX_BYTES,
  passwordByteLength,
  passwordExceedsLimit,
  passwordLimitMessage,
} from "./password-limit";

const AT_LIMIT = "Aa1!" + "a".repeat(PASSWORD_MAX_BYTES - 4);
// Two bytes per character in UTF-8, so this pairs up where a character count would not.
const PERSIAN_AT_LIMIT = "Aa1!" + "\u0633".repeat((PASSWORD_MAX_BYTES - 4) / 2);

describe("password byte limit", () => {
  it("counts bytes rather than characters", () => {
    expect(passwordByteLength(AT_LIMIT)).toBe(PASSWORD_MAX_BYTES);
    expect(passwordByteLength(PERSIAN_AT_LIMIT)).toBe(PASSWORD_MAX_BYTES);
    expect(passwordByteLength("س")).toBe(2);
    expect(passwordByteLength("a")).toBe(1);
  });

  it("accepts a password exactly at the limit", () => {
    expect(passwordExceedsLimit(AT_LIMIT)).toBe(false);
    expect(passwordExceedsLimit(PERSIAN_AT_LIMIT)).toBe(false);
    expect(passwordLimitMessage(AT_LIMIT)).toBeNull();
    expect(passwordLimitMessage(PERSIAN_AT_LIMIT)).toBeNull();
  });

  it("refuses one byte over the limit", () => {
    expect(passwordExceedsLimit(AT_LIMIT + "a")).toBe(true);
  });

  it("refuses a password that is short in characters but long in bytes", () => {
    // The case a `maxLength={72}` or `value.length > 72` check would let through.
    const persian = "Aa1!" + "\u0633".repeat((PASSWORD_MAX_BYTES - 4) / 2 + 1);

    expect([...persian].length).toBeLessThan(PASSWORD_MAX_BYTES);
    expect(passwordExceedsLimit(persian)).toBe(true);
    expect(passwordLimitMessage(persian)).not.toBeNull();
  });

  it("does not claim ASCII-only passwords have multi-byte characters", () => {
    const message = passwordLimitMessage(AT_LIMIT + "a");

    expect(message).toContain("73 characters and 73 bytes");
    expect(message).not.toContain("more than one byte");
  });

  it("names both counts for a multi-byte password", () => {
    const persian = "Aa1!" + "\u0633".repeat((PASSWORD_MAX_BYTES - 4) / 2 + 1);
    const message = passwordLimitMessage(persian);

    expect(message).toContain(`${[...persian].length} characters`);
    expect(message).toContain(`${passwordByteLength(persian)} bytes`);
    expect(message).toContain("more than one byte");
  });

  it("states the limit so the message matches the backend's", () => {
    expect(passwordLimitMessage(AT_LIMIT + "a")).toContain(`at most ${PASSWORD_MAX_BYTES} bytes`);
  });
});
