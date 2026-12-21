"use client";

import { useMemo } from "react";

import {
  atlasRollup,
  buildAtlasIndexFromSnapshot,
  flattenScopeRefs,
  type AtlasKeyResultSnapshot,
  type AtlasSnapshotResponse,
  type AtlasTaskSnapshot,
} from "@/lib/atlas";
import { nearestAncestorId } from "@/components/atlas-shell/nodeMutation";
import { parseDateOrNull } from "@/components/atlas-shell/shellDateUtils";
import { normalizeTaskStatus } from "@/components/atlas-shell/shellUiUtils";

export type AtlasRuntime = ReturnType<typeof buildAtlasIndexFromSnapshot>;

type UseAtlasViewDataInput = {
  snapshotPayload: AtlasSnapshotResponse | null;
  lens: string;
  nodeQuery: string;
  selectedRef: string;
  focusTaskRef: string;
};

export default function useAtlasViewData({
  snapshotPayload,
  lens,
  nodeQuery,
  selectedRef,
  focusTaskRef,
}: UseAtlasViewDataInput) {
  const atlasRuntime = useMemo(() => {
    if (!snapshotPayload) {
      return null;
    }
    return buildAtlasIndexFromSnapshot(snapshotPayload);
  }, [snapshotPayload]);

  const rollup = useMemo(() => {
    if (!atlasRuntime) {
      return null;
    }
    return atlasRollup(atlasRuntime.index);
  }, [atlasRuntime]);

  const allScopeRefs = useMemo(() => {
    if (!atlasRuntime) {
      return [];
    }
    return flattenScopeRefs(atlasRuntime.roots, atlasRuntime.index);
  }, [atlasRuntime]);

  const taskRefs = useMemo(() => {
    if (!atlasRuntime) {
      return [];
    }
    return allScopeRefs.filter((ref) => {
      const type = atlasRuntime.index[ref]?.type;
      return type === "INITIATIVE" || type === "TASK";
    });
  }, [allScopeRefs, atlasRuntime]);

  const filteredRefs = useMemo(() => {
    if (!atlasRuntime) {
      return [];
    }
    const rankByLens = (ref: string): number => {
      const meta = atlasRuntime.index[ref];
      if (!meta) {
        return Number.NEGATIVE_INFINITY;
      }
      if (lens === "health") {
        let score = 0;
        const progressPenalty = Math.max(0, 100 - Math.max(0, Math.min(100, meta.progress)));
        if (meta.type === "INITIATIVE" || meta.type === "TASK") {
          const task = meta.node as AtlasTaskSnapshot;
          const status = normalizeTaskStatus(task.status);
          if (status === "BLOCKED") {
            score += 80;
          } else if (status === "IN_PROGRESS") {
            score += 35;
          } else if (status === "TODO") {
            score += 45;
          }
          const deadline = parseDateOrNull(task.deadline);
          if (deadline && status !== "DONE") {
            const now = Date.now();
            const deltaMs = deadline.getTime() - now;
            if (deltaMs < 0) {
              score += 70;
            } else if (deltaMs <= 3 * 24 * 60 * 60 * 1000) {
              score += 35;
            }
          }
          score += progressPenalty * 0.45;
        } else if (meta.type === "KEY_RESULT") {
          const kr = meta.node as AtlasKeyResultSnapshot;
          const deadlineState = String(kr.ai_deadline_state || "").trim().toLowerCase();
          if (
            deadlineState.includes("overdue") ||
            deadlineState.includes("risk") ||
            deadlineState.includes("at_risk")
          ) {
            score += 60;
          }
          score += progressPenalty * 0.6;
        } else if (meta.type === "OBJECTIVE") {
          score += progressPenalty * 0.5;
        } else {
          score += progressPenalty * 0.4;
        }
        return score;
      }
      if (lens === "owner") {
        const ownerBucket = String(meta.ownerName || "").trim().toLowerCase();
        const ownerHash = ownerBucket
          .split("")
          .reduce((acc, ch) => (acc * 31 + ch.charCodeAt(0)) >>> 0, 0);
        return ownerHash;
      }
      return 0;
    };

    const query = nodeQuery.trim().toLowerCase();
    const base = allScopeRefs.filter((ref) => {
      const meta = atlasRuntime.index[ref];
      if (!meta) {
        return false;
      }
      if (!query) {
        return true;
      }
      return (
        meta.titleLower.includes(query) ||
        meta.description.toLowerCase().includes(query) ||
        meta.ownerName.toLowerCase().includes(query) ||
        meta.ref.includes(query)
      );
    });

    if (lens === "health") {
      return [...base].sort((left, right) => {
        const scoreDelta = rankByLens(right) - rankByLens(left);
        if (scoreDelta !== 0) {
          return scoreDelta;
        }
        const leftMeta = atlasRuntime.index[left];
        const rightMeta = atlasRuntime.index[right];
        const depthDelta = (leftMeta?.depth || 0) - (rightMeta?.depth || 0);
        if (depthDelta !== 0) {
          return depthDelta;
        }
        return String(leftMeta?.title || "").localeCompare(String(rightMeta?.title || ""));
      });
    }

    if (lens === "owner") {
      return [...base].sort((left, right) => {
        const leftMeta = atlasRuntime.index[left];
        const rightMeta = atlasRuntime.index[right];
        const ownerDelta = String(leftMeta?.ownerName || "").localeCompare(String(rightMeta?.ownerName || ""));
        if (ownerDelta !== 0) {
          return ownerDelta;
        }
        const depthDelta = (leftMeta?.depth || 0) - (rightMeta?.depth || 0);
        if (depthDelta !== 0) {
          return depthDelta;
        }
        return String(leftMeta?.title || "").localeCompare(String(rightMeta?.title || ""));
      });
    }

    return base;
  }, [allScopeRefs, atlasRuntime, lens, nodeQuery]);

  const selectedMeta = useMemo(() => {
    if (!atlasRuntime || !selectedRef) {
      return null;
    }
    return atlasRuntime.index[selectedRef] || null;
  }, [atlasRuntime, selectedRef]);

  const focusTaskMeta = useMemo(() => {
    if (!atlasRuntime || !focusTaskRef) {
      return null;
    }
    const meta = atlasRuntime.index[focusTaskRef];
    if (!meta || (meta.type !== "INITIATIVE" && meta.type !== "TASK")) {
      return null;
    }
    return meta;
  }, [atlasRuntime, focusTaskRef]);

  const focusTaskStartedAt = useMemo(() => {
    if (
      !focusTaskMeta ||
      (focusTaskMeta.type !== "INITIATIVE" && focusTaskMeta.type !== "TASK")
    ) {
      return "";
    }
    const task = focusTaskMeta.node as AtlasTaskSnapshot;
    return String(task.timer_started_at || "").trim();
  }, [focusTaskMeta]);

  const createContext = useMemo(() => {
    return {
      goalId: nearestAncestorId(selectedMeta, atlasRuntime?.index || null, "GOAL"),
      objectiveId: nearestAncestorId(selectedMeta, atlasRuntime?.index || null, "OBJECTIVE"),
      keyResultId: nearestAncestorId(selectedMeta, atlasRuntime?.index || null, "KEY_RESULT"),
    };
  }, [atlasRuntime, selectedMeta]);

  return {
    atlasRuntime,
    rollup,
    allScopeRefs,
    taskRefs,
    filteredRefs,
    selectedMeta,
    focusTaskMeta,
    focusTaskStartedAt,
    createContext,
  };
}
