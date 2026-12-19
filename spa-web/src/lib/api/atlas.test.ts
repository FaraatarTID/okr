import { describe, expect, it, vi, beforeEach } from "vitest";

import { readAtlasSnapshot, readBackendQuery, readCyclesQuery } from "@/lib/api/atlas";

describe("readAtlasSnapshot", () => {
  const originalFetch = globalThis.fetch;

  beforeEach(() => {
    vi.restoreAllMocks();
    globalThis.fetch = originalFetch;
  });

  it("requests canonical-only snapshots and drops the legacy mirror client-side", async () => {
    const initiative = {
      id: 4,
      title: "Ship it",
      description: "",
      effort_ratio: 40,
      progress: 40,
      deadline: null,
      timer_started_at: null,
      status: "IN_PROGRESS",
      total_time_spent: 20,
      estimated_minutes: 50,
      assignee_id: 1,
    };
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(
        JSON.stringify({
          goals: [
            {
              id: 1,
              title: "Goal",
              objectives: [
                {
                  id: 2,
                  title: "Objective",
                  key_results: [
                    {
                      id: 3,
                      title: "KR",
                      initiatives: [initiative],
                      // Simulate a legacy backend that still sends the mirror.
                      tasks: [initiative],
                    },
                  ],
                },
              ],
            },
          ],
          users_map: { 1: "Alice" },
          revision: "rev-1",
        }),
        { status: 200 },
      ),
    );
    globalThis.fetch = fetchMock;

    const result = await readAtlasSnapshot({
      actor_username: "alice",
      cycle_id: 12,
      known_revision: "rev-0",
    });

    const init = fetchMock.mock.calls[0]?.[1] as RequestInit;
    expect(JSON.parse(String(init.body))).toMatchObject({
      include_legacy_mirrors: false,
      known_revision: "rev-0",
    });
    expect(result.revision).toBe("rev-1");
    expect(result.unchanged).toBe(false);
    const keyResult = result.snapshot?.goals[0]?.objectives[0]?.key_results[0];
    expect(keyResult).not.toHaveProperty("tasks");
    expect(keyResult?.initiatives?.[0]).not.toHaveProperty("progress");
    expect(keyResult?.initiatives?.[0]?.effort_ratio).toBe(40);
  });

  it("returns a lightweight unchanged result without remapping goals", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValue(
        new Response(
          JSON.stringify({ revision: "rev-1", unchanged: true }),
          { status: 200 },
        ),
      );
    globalThis.fetch = fetchMock;

    const result = await readAtlasSnapshot({
      actor_username: "alice",
      cycle_id: 12,
      known_revision: "rev-1",
    });

    expect(result).toEqual({
      snapshot: null,
      revision: "rev-1",
      unchanged: true,
    });
  });
});

describe("readBackendQuery", () => {
  const originalFetch = globalThis.fetch;

  beforeEach(() => {
    vi.restoreAllMocks();
    globalThis.fetch = originalFetch;
  });

  it("retries transient network failures before succeeding", async () => {
    const fetchMock = vi.fn()
      .mockRejectedValueOnce(new Error("fetch failed"))
      .mockResolvedValueOnce(new Response(JSON.stringify({ users: [{ id: 1 }] }), { status: 200 }));
    globalThis.fetch = fetchMock;

    const payload = await readBackendQuery({
      actor_username: "alice",
      kind: "users.all",
    });

    expect(payload.users).toEqual([{ id: 1 }]);
    expect(fetchMock).toHaveBeenCalledTimes(2);
  });

  it("retries transient read-query responses before succeeding", async () => {
    const fetchMock = vi.fn()
      .mockResolvedValueOnce(new Response("backend busy", { status: 503 }))
      .mockResolvedValueOnce(new Response(JSON.stringify({ teams: [{ id: 2 }] }), { status: 200 }));
    globalThis.fetch = fetchMock;

    const payload = await readBackendQuery({
      actor_username: "alice",
      kind: "teams.all",
    });

    expect(payload.teams).toEqual([{ id: 2 }]);
    expect(fetchMock).toHaveBeenCalledTimes(2);
  });
});

// Both read paths used to own their own timeout helper, which is the reason
// `perAttemptTimeoutMs` inside retryWithFetch was never read. The deadline now
// lives in the helper and can only reach the network if the signal is forwarded
// to fetch, so that is asserted here instead of being left to review.
describe("read paths forward the per-attempt abort signal", () => {
  const originalFetch = globalThis.fetch;

  beforeEach(() => {
    vi.restoreAllMocks();
    globalThis.fetch = originalFetch;
  });

  it("forwards an AbortSignal for readCyclesQuery", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValue(new Response(JSON.stringify({ cycles: [] }), { status: 200 }));
    globalThis.fetch = fetchMock;

    await readCyclesQuery({ actor_username: "alice", kind: "cycles.all" });

    const init = fetchMock.mock.calls[0]?.[1] as RequestInit;
    expect(typeof init.signal?.addEventListener).toBe("function");
    expect(init.signal?.aborted).toBe(false);
  });

  it("forwards an AbortSignal for readBackendQuery", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValue(new Response(JSON.stringify({ users: [] }), { status: 200 }));
    globalThis.fetch = fetchMock;

    await readBackendQuery({ actor_username: "alice", kind: "users.all" });

    const init = fetchMock.mock.calls[0]?.[1] as RequestInit;
    expect(typeof init.signal?.addEventListener).toBe("function");
    expect(init.signal?.aborted).toBe(false);
  });
});
