import { readFileSync } from "node:fs";

import { describe, expect, it } from "vitest";

import { isProductionRuntime } from "../src/config.js";

type Vector = Record<string, string | undefined> & {
  name: string;
  verdict: "production" | "development";
};

const fixture = new URL(
  "../../tests/fixtures/runtime_env_verdicts.json",
  import.meta.url,
);
const vectors: { env_names: string[]; cases: Vector[] } = JSON.parse(
  readFileSync(fixture, "utf8"),
);

// The same table the pytest suite reads: one rule, two languages, one answer.
describe("runtime environment verdicts (shared with Python)", () => {
  for (const vector of vectors.cases) {
    it(`${vector.name} -> ${vector.verdict}`, () => {
      const env: NodeJS.ProcessEnv = {};
      for (const name of vectors.env_names) {
        const value = vector[name.toLowerCase()];
        if (value !== undefined) {
          env[name] = value;
        }
      }

      expect(isProductionRuntime(env)).toBe(vector.verdict === "production");
    });
  }
});