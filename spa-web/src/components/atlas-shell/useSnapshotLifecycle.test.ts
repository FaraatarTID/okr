import { act, renderHook } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import * as api from "@/lib/api";
import type { AuthUser } from "@/lib/api";
import useSnapshotLifecycle from "@/components/atlas-shell/useSnapshotLifecycle";

vi.mock("@/lib/api", () => ({
  readAtlasSnapshot: vi.fn(),
}));

const baseUser: AuthUser = {
  id: 1,
  username: "alice",
  display_name: "Alice",
  role: "member",
};

const fullResult = (snapshot: unknown, revision = "r1") =>
  ({
    snapshot,
    revision,
    unchanged: false,
  }) as never;

describe("useSnapshotLifecycle", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    vi.clearAllMocks();
    vi.useRealTimers();
  });

  it("loads snapshot for a user with parsed cycle context", async () => {
    const readAtlasSnapshotMock = vi.mocked(api.readAtlasSnapshot);
    readAtlasSnapshotMock.mockResolvedValue(
      fullResult({ roots: [], index: {}, users_map: {} }),
    );

    const { result } = renderHook(() =>
      useSnapshotLifecycle({
        user: baseUser,
        mode: "dashboard",
        parsedCycleId: 12,
        ownerIds: [1, 2],
        ownerIdsError: "",
      }),
    );

    await act(async () => {
      await result.current.loadSnapshotForUser(baseUser);
    });

    expect(readAtlasSnapshotMock).toHaveBeenCalledWith(
      expect.objectContaining({
        actor_username: "alice",
        cycle_id: 12,
        owner_ids: [1, 2],
      }),
    );
    expect(result.current.snapshotPayload).not.toBeNull();
  });

  it("uses the server revision and keeps the previous object on unchanged polls", async () => {
    const readAtlasSnapshotMock = vi.mocked(api.readAtlasSnapshot);
    const firstSnapshot = { roots: [1], index: {}, users_map: {} };
    const changedSnapshot = { roots: [1, 2], index: {}, users_map: {} };
    const ownerIds = [1];
    let version = "r1";
    readAtlasSnapshotMock.mockImplementation(async (input) => {
      if (input.known_revision === "r1" && version === "r1") {
        return { snapshot: null, revision: "r1", unchanged: true };
      }
      if (version === "r1") {
        return fullResult(firstSnapshot, "r1");
      }
      return fullResult(changedSnapshot, "r2");
    });

    const { result } = renderHook(() =>
      useSnapshotLifecycle({
        user: baseUser,
        mode: "atlas",
        parsedCycleId: 12,
        ownerIds,
        ownerIdsError: "",
      }),
    );

    await act(async () => {
      await result.current.loadSnapshotForUser(baseUser);
    });
    const first = result.current.snapshotPayload;
    expect(first).toBe(firstSnapshot);

    await act(async () => {
      await result.current.loadSnapshotForUser(baseUser);
    });
    expect(result.current.snapshotPayload).toBe(first);
    expect(readAtlasSnapshotMock).toHaveBeenLastCalledWith(
      expect.objectContaining({ known_revision: "r1" }),
    );

    version = "r2";
    await act(async () => {
      await result.current.loadSnapshotForUser(baseUser);
    });
    expect(result.current.snapshotPayload).toBe(changedSnapshot);
    expect(result.current.snapshotPayload).not.toBe(first);
  });

  it("clears snapshot payload on explicit clear", async () => {
    const readAtlasSnapshotMock = vi.mocked(api.readAtlasSnapshot);
    readAtlasSnapshotMock.mockResolvedValue(
      fullResult({ roots: [], index: {}, users_map: {} }),
    );

    const { result } = renderHook(() =>
      useSnapshotLifecycle({
        user: baseUser,
        mode: "dashboard",
        parsedCycleId: 9,
        ownerIds: undefined,
        ownerIdsError: "",
      }),
    );

    await act(async () => {
      await result.current.loadSnapshotForUser(baseUser);
    });
    expect(result.current.snapshotPayload).not.toBeNull();

    act(() => {
      result.current.clearSnapshot();
    });
    expect(result.current.snapshotPayload).toBeNull();

    readAtlasSnapshotMock.mockClear();
    await act(async () => {
      await result.current.loadSnapshotForUser(baseUser);
    });
    expect(readAtlasSnapshotMock).toHaveBeenCalledWith(
      expect.not.objectContaining({ known_revision: expect.anything() }),
    );
  });

  it("does not request snapshot when cycle is unresolved", async () => {
    const readAtlasSnapshotMock = vi.mocked(api.readAtlasSnapshot);

    const { result } = renderHook(() =>
      useSnapshotLifecycle({
        user: baseUser,
        mode: "dashboard",
        parsedCycleId: null,
        ownerIds: undefined,
        ownerIdsError: "",
      }),
    );

    await act(async () => {
      await result.current.loadSnapshotForUser(baseUser);
    });

    expect(readAtlasSnapshotMock).not.toHaveBeenCalled();
    expect(result.current.snapshotPayload).toBeNull();
  });

  it("ignores a stale snapshot response after switching cycles", async () => {
    const readAtlasSnapshotMock = vi.mocked(api.readAtlasSnapshot);
    let resolveFirst: ((value: never) => void) | undefined;
    let resolveSecond: ((value: never) => void) | undefined;
    readAtlasSnapshotMock
      .mockImplementationOnce(
        () =>
          new Promise((resolve) => {
            resolveFirst = resolve;
          }),
      )
      .mockImplementationOnce(
        () =>
          new Promise((resolve) => {
            resolveSecond = resolve;
          }),
      );

    const { result } = renderHook(() =>
      useSnapshotLifecycle({
        user: baseUser,
        mode: "atlas",
        parsedCycleId: 1,
        ownerIds: undefined,
        ownerIdsError: "",
      }),
    );

    let firstLoad: Promise<void>;
    let secondLoad: Promise<void>;
    await act(async () => {
      firstLoad = result.current.loadSnapshotForUser(baseUser);
      await Promise.resolve();
    });
    await act(async () => {
      // Both loads are awaited at the end of the test. Their responses are
      // resolved out of order below, which is the behaviour under test.
      secondLoad = result.current.loadSnapshotForUser(baseUser);
      await Promise.resolve();
    });

    const managerSnapshot = { goals: [{ id: 2 }], users_map: {} };
    const oldSnapshot = { goals: [{ id: 1 }], users_map: {} };
    await act(async () => {
      resolveSecond?.(fullResult(managerSnapshot, "r2"));
      await Promise.resolve();
    });
    expect(result.current.snapshotPayload).toEqual(managerSnapshot);

    await act(async () => {
      resolveFirst?.(fullResult(oldSnapshot, "r1"));
      await Promise.resolve();
    });
    expect(result.current.snapshotPayload).toEqual(managerSnapshot);
    await firstLoad!;
    await secondLoad!;
  });

  it("keeps one polling interval across mode changes and polls only with current Atlas mode", async () => {
    vi.useFakeTimers();
    const readAtlasSnapshotMock = vi.mocked(api.readAtlasSnapshot);
    readAtlasSnapshotMock.mockResolvedValue(
      fullResult({ roots: [], index: {}, users_map: {} }),
    );
    const setIntervalSpy = vi.spyOn(window, "setInterval");
    const clearIntervalSpy = vi.spyOn(window, "clearInterval");
    const ownerIds = [1, 2];
    const pollTimerIds = () =>
      setIntervalSpy.mock.calls.flatMap(([, delay], index) =>
        delay === 45_000 ? [setIntervalSpy.mock.results[index]?.value] : [],
      );
    const clearedPollIntervals = () =>
      clearIntervalSpy.mock.calls.filter(([timer]) => pollTimerIds().includes(timer));

    const { rerender, unmount } = renderHook(
      ({ mode }) =>
        useSnapshotLifecycle({
          user: baseUser,
          mode,
          parsedCycleId: 12,
          ownerIds,
          ownerIdsError: "",
        }),
      { initialProps: { mode: "atlas" } },
    );

    await act(async () => {
      await vi.advanceTimersByTimeAsync(0);
    });
    expect(pollTimerIds()).toHaveLength(1);
    expect(readAtlasSnapshotMock).toHaveBeenCalledWith(
      expect.objectContaining({ include_analysis: true }),
    );
    readAtlasSnapshotMock.mockClear();

    rerender({ mode: "dashboard" });
    expect(pollTimerIds()).toHaveLength(1);
    expect(clearedPollIntervals()).toHaveLength(0);
    await act(async () => {
      await vi.advanceTimersByTimeAsync(0);
    });
    expect(readAtlasSnapshotMock).toHaveBeenCalledWith(
      expect.objectContaining({ include_analysis: false }),
    );
    readAtlasSnapshotMock.mockClear();
    await act(async () => {
      await vi.advanceTimersByTimeAsync(45_000);
    });
    expect(readAtlasSnapshotMock).not.toHaveBeenCalled();

    rerender({ mode: "atlas" });
    expect(pollTimerIds()).toHaveLength(1);
    expect(clearedPollIntervals()).toHaveLength(0);
    await act(async () => {
      await vi.advanceTimersByTimeAsync(0);
    });
    expect(readAtlasSnapshotMock).toHaveBeenCalledWith(
      expect.objectContaining({ include_analysis: true }),
    );
    readAtlasSnapshotMock.mockClear();
    await act(async () => {
      await vi.advanceTimersByTimeAsync(45_000);
    });
    expect(readAtlasSnapshotMock).toHaveBeenCalledTimes(1);
    expect(readAtlasSnapshotMock).toHaveBeenCalledWith(
      expect.objectContaining({ include_analysis: true }),
    );

    unmount();
    expect(clearedPollIntervals()).toHaveLength(1);
  });

  it("resets the revision when the cycle scope changes", async () => {
    vi.useFakeTimers();
    const readAtlasSnapshotMock = vi.mocked(api.readAtlasSnapshot);
    const ownerIds = [1];
    const cycle12Snapshot = { roots: [12], index: {}, users_map: {} };
    const cycle13Snapshot = { roots: [13], index: {}, users_map: {} };
    readAtlasSnapshotMock.mockImplementation(async (input) => {
      if (input.cycle_id === 12) {
        return fullResult(cycle12Snapshot, "r1");
      }
      // Deliberately reuse the same revision token to prove the SPA resets
      // its cache key instead of trusting an unchanged response across scopes.
      return fullResult(cycle13Snapshot, "r1");
    });

    const { result, rerender } = renderHook(
      ({ cycleId }) =>
        useSnapshotLifecycle({
          user: baseUser,
          mode: "atlas",
          parsedCycleId: cycleId,
          ownerIds,
          ownerIdsError: "",
        }),
      { initialProps: { cycleId: 12 } },
    );

    await act(async () => {
      await vi.advanceTimersByTimeAsync(0);
    });
    expect(result.current.snapshotPayload).toBe(cycle12Snapshot);
    readAtlasSnapshotMock.mockClear();

    rerender({ cycleId: 13 });
    await act(async () => {
      await vi.advanceTimersByTimeAsync(0);
    });
    expect(readAtlasSnapshotMock).toHaveBeenCalledWith(
      expect.objectContaining({ cycle_id: 13 }),
    );
    expect(readAtlasSnapshotMock).toHaveBeenCalledWith(
      expect.not.objectContaining({ known_revision: expect.anything() }),
    );
    expect(result.current.snapshotPayload).toBe(cycle13Snapshot);
  });

  it("pauses snapshot polling while the page is hidden", async () => {
    vi.useFakeTimers();
    const readAtlasSnapshotMock = vi.mocked(api.readAtlasSnapshot);
    readAtlasSnapshotMock.mockResolvedValue(
      fullResult({ roots: [], index: {}, users_map: {} }),
    );
    const descriptor = Object.getOwnPropertyDescriptor(
      document,
      "visibilityState",
    );
    let visibility: DocumentVisibilityState = "hidden";
    const ownerIds = [1];
    Object.defineProperty(document, "visibilityState", {
      configurable: true,
      get: () => visibility,
    });
    try {
      const { unmount } = renderHook(() =>
        useSnapshotLifecycle({
          user: baseUser,
          mode: "atlas",
          parsedCycleId: 12,
          ownerIds,
          ownerIdsError: "",
        }),
      );

      await act(async () => {
        await vi.advanceTimersByTimeAsync(0);
      });
      readAtlasSnapshotMock.mockClear();

      await act(async () => {
        await vi.advanceTimersByTimeAsync(45_000);
      });
      expect(readAtlasSnapshotMock).not.toHaveBeenCalled();

      visibility = "visible";
      await act(async () => {
        document.dispatchEvent(new Event("visibilitychange"));
        await Promise.resolve();
      });
      expect(readAtlasSnapshotMock).toHaveBeenCalledTimes(1);

      await act(async () => {
        await vi.advanceTimersByTimeAsync(45_000);
      });
      expect(readAtlasSnapshotMock).toHaveBeenCalledTimes(2);
      unmount();
    } finally {
      if (descriptor) {
        Object.defineProperty(document, "visibilityState", descriptor);
      } else {
        delete (document as unknown as { visibilityState?: string }).visibilityState;
      }
    }
  });
});
