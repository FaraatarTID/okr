"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import type { AtlasSnapshotResponse } from "@/lib/atlas";
import { readAtlasSnapshot, type AuthUser } from "@/lib/api";

type UseSnapshotLifecycleInput = {
  user: AuthUser | null;
  mode: string;
  parsedCycleId: number | null;
  ownerIds: number[] | undefined;
  ownerIdsError: string;
};

const SNAPSHOT_POLL_INTERVAL_MS = 45_000;

export default function useSnapshotLifecycle({
  user,
  mode,
  parsedCycleId,
  ownerIds,
  ownerIdsError,
}: UseSnapshotLifecycleInput) {
  const snapshotPollIntervalMs = SNAPSHOT_POLL_INTERVAL_MS;
  const modeRef = useRef(mode);
  modeRef.current = mode;
  const [snapshotPending, setSnapshotPending] = useState(false);
  const [snapshotError, setSnapshotError] = useState("");
  const [snapshotPayload, setSnapshotPayload] = useState<AtlasSnapshotResponse | null>(null);
  const snapshotRequestIdRef = useRef(0);
  const snapshotRevisionRef = useRef("");

  const clearSnapshot = useCallback(() => {
    snapshotRevisionRef.current = "";
    setSnapshotPayload(null);
  }, []);

  const loadSnapshotForUser = useCallback(
    async (activeUser: AuthUser): Promise<void> => {
      if (!parsedCycleId || ownerIdsError) {
        return;
      }
      const requestId = snapshotRequestIdRef.current + 1;
      snapshotRequestIdRef.current = requestId;
      const previousRevision = snapshotRevisionRef.current;
      const result = await readAtlasSnapshot({
        actor_username: activeUser.username,
        cycle_id: parsedCycleId,
        // Raw AI analysis is only needed by the Atlas inspector. Keeping it
        // out of dashboard/timeline/weekly payloads avoids serializing and
        // transferring large JSON blobs on every navigation.
        include_analysis: modeRef.current === "atlas",
        owner_ids: ownerIds,
        known_revision: previousRevision || undefined,
      });
      if (snapshotRequestIdRef.current !== requestId) {
        return;
      }
      if (result.revision) {
        snapshotRevisionRef.current = result.revision;
      }
      // The server confirms unchanged snapshots with a lightweight revision
      // response. Keep the existing object so memoized views do not redraw.
      if (result.unchanged || (result.revision && result.revision === previousRevision)) {
        return;
      }
      if (result.snapshot) {
        setSnapshotPayload(result.snapshot);
      }
    },
    [ownerIds, ownerIdsError, parsedCycleId],
  );

  useEffect(() => {
    if (!user || !parsedCycleId || ownerIdsError) {
      snapshotRevisionRef.current = "";
      if (!parsedCycleId || ownerIdsError) {
        setSnapshotPayload(null);
      }
      setSnapshotPending(false);
      return;
    }

    // Cycle, owner filter, or mode changes produce a different snapshot scope.
    // Start that scope with a full snapshot request rather than reusing the prior revision.
    snapshotRevisionRef.current = "";
    let active = true;
    snapshotRequestIdRef.current += 1;
    setSnapshotPending(true);
    setSnapshotError("");
    const bootstrapGeneration = snapshotRequestIdRef.current;

    // Yield one event-loop turn so callers can explicitly trigger a load
    // during the same render cycle without racing the automatic bootstrap.
    // This replaces the former 200 ms delay without adding user-visible wait.
    const bootstrapTimer = window.setTimeout(() => {
      if (!active || snapshotRequestIdRef.current !== bootstrapGeneration) {
        return;
      }
      void (async () => {
        try {
          await loadSnapshotForUser(user);
        } catch (error) {
          if (!active) {
            return;
          }
          snapshotRevisionRef.current = "";
          setSnapshotError(String(error instanceof Error ? error.message : error));
          setSnapshotPayload(null);
        } finally {
          if (active) {
            setSnapshotPending(false);
          }
        }
      })();
    }, 0);

    return () => {
      active = false;
      snapshotRequestIdRef.current += 1;
      window.clearTimeout(bootstrapTimer);
    };
  }, [loadSnapshotForUser, mode, ownerIds, ownerIdsError, parsedCycleId, user]);

  useEffect(() => {
    if (!user || !parsedCycleId || ownerIdsError) {
      return;
    }

    let active = true;
    const poll = () => {
      if (modeRef.current !== "atlas") {
        return;
      }
      if (typeof document !== "undefined" && document.visibilityState !== "visible") {
        return;
      }
      void (async () => {
        try {
          await loadSnapshotForUser(user);
          if (active) {
            setSnapshotError("");
          }
        } catch (error) {
          if (!active) {
            return;
          }
          setSnapshotError(String(error instanceof Error ? error.message : error));
        }
      })();
    };
    const pollTimer = window.setInterval(poll, snapshotPollIntervalMs);
    const handleVisibilityChange = () => {
      if (document.visibilityState === "visible") {
        poll();
      }
    };
    document.addEventListener("visibilitychange", handleVisibilityChange);

    return () => {
      active = false;
      document.removeEventListener("visibilitychange", handleVisibilityChange);
      window.clearInterval(pollTimer);
    };
  }, [loadSnapshotForUser, ownerIds, ownerIdsError, parsedCycleId, snapshotPollIntervalMs, user]);

  return {
    snapshotPending,
    snapshotError,
    snapshotPayload,
    clearSnapshot,
    loadSnapshotForUser,
  };
}
