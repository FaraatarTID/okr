import { describe, expect, it, vi } from "vitest";

import {
  PASSWORD_ROTATION_REQUIRED_CODE,
  PasswordRotationRequiredError,
  forcedPasswordChangeUrl,
  redirectToForcedPasswordChange,
  rotationRequiredFromPayload,
} from "@/lib/api/rotation";

describe("forcedPasswordChangeUrl", () => {
  it("always marks the panel with the flag parameter", () => {
    expect(forcedPasswordChangeUrl()).toBe("/login?change_password=1");
  });

  it("preserves an in-app destination so the user returns after rotating", () => {
    expect(forcedPasswordChangeUrl("/dashboard?cycle=7")).toBe(
      "/login?change_password=1&return_to=%2Fdashboard%3Fcycle%3D7",
    );
  });

  it.each(["https://evil.example/", "//evil.example/x"])(
    "refuses %s as a destination",
    (target) => {
      expect(forcedPasswordChangeUrl(target)).toBe("/login?change_password=1");
    },
  );
});

describe("rotationRequiredFromPayload", () => {
  it("recognizes the documented detail string", () => {
    expect(rotationRequiredFromPayload({ detail: PASSWORD_ROTATION_REQUIRED_CODE })).toBe(
      true,
    );
  });

  it("recognizes the structured detail shape the other refusals use", () => {
    expect(
      rotationRequiredFromPayload({ detail: { code: PASSWORD_ROTATION_REQUIRED_CODE } }),
    ).toBe(true);
  });

  it("recognizes a top-level error code", () => {
    expect(rotationRequiredFromPayload({ error_code: PASSWORD_ROTATION_REQUIRED_CODE })).toBe(
      true,
    );
  });

  it.each([null, undefined, "PASSWORD_CHANGE_REQUIRED", {}, { detail: "forbidden" }])(
    "ignores %s",
    (payload) => {
      expect(rotationRequiredFromPayload(payload)).toBe(false);
    },
  );
});

describe("redirectToForcedPasswordChange", () => {
  it("navigates to the panel and keeps the current location", () => {
    const navigate = vi.fn();
    redirectToForcedPasswordChange(navigate, "/team/7?tab=members");
    expect(navigate).toHaveBeenCalledWith(
      "/login?change_password=1&return_to=%2Fteam%2F7%3Ftab%3Dmembers",
    );
  });

  it("names the failure so a caller can tell it apart from a generic error", () => {
    expect(new PasswordRotationRequiredError("x").name).toBe("PasswordRotationRequiredError");
  });
});
