import { describe, expect, it } from "vitest";

import {
  buildDeepLinkQuery,
  normalizeFocusTaskRef,
  parseDeepLink,
} from "@/lib/deeplink";

describe("deeplink lens normalization", () => {
  it("maps legacy scope/branch lens aliases to canonical values", () => {
    expect(parseDeepLink("?lens=scope").lens).toBe("focus");
    expect(parseDeepLink("?lens=branch").lens).toBe("owner");
  });

  it("serializes only canonical lens values", () => {
    expect(buildDeepLinkQuery({ lens: "scope" })).toBe("");
    expect(buildDeepLinkQuery({ lens: "branch" })).toBe("lens=owner");
  });

  it("normalizes both canonical and legacy timer focus refs", () => {
    expect(normalizeFocusTaskRef("initiative_12")).toBe("initiative_12");
    expect(normalizeFocusTaskRef("task_12")).toBe("task_12");
    expect(normalizeFocusTaskRef("goal_12")).toBe("");
  });
});
