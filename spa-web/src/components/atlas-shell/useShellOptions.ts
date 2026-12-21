"use client";

import { useMemo } from "react";

import type { AtlasSnapshotResponse } from "@/lib/atlas";
import type {
  AuthUser,
  CycleSummary,
  ReadQueryUser,
} from "@/lib/api";
import { SIDEBAR_ITEMS } from "@/components/atlas-shell/navigation";
import {
  cyclePeriodLabel,
  type ResolvedCycleLike,
} from "@/components/atlas-shell/shellUiUtils";

type ResolvedCycleOption = ResolvedCycleLike & { is_active?: boolean };

type UseShellOptionsInput = {
  user: AuthUser | null;
  isAdmin: boolean;
  isManager: boolean;
  adminUsers: ReadQueryUser[];
  snapshotPayload: AtlasSnapshotResponse | null;
  selectedOwnerIds: number[];
  sessionCycles: CycleSummary[];
  resolvedCycle: ResolvedCycleOption | null;
};

export default function useShellOptions({
  user,
  isAdmin,
  isManager,
  adminUsers,
  snapshotPayload,
  selectedOwnerIds,
  sessionCycles,
  resolvedCycle,
}: UseShellOptionsInput) {
  const ownerFilterOptions = useMemo(() => {
    const deduped = new Map<number, string>();
    if (user?.id && user.id > 0) {
      const selfLabel = String(user.display_name || user.username || `User #${user.id}`).trim();
      deduped.set(user.id, selfLabel || `User #${user.id}`);
    }
    for (const adminUser of adminUsers) {
      const userId = Number(adminUser.id);
      if (!Number.isFinite(userId) || userId <= 0) {
        continue;
      }
      const displayName = String(adminUser.display_name || "").trim();
      const username = String(adminUser.username || "").trim();
      deduped.set(userId, displayName || username || `User #${userId}`);
    }
    const usersMap = snapshotPayload?.users_map || {};
    for (const [key, value] of Object.entries(usersMap)) {
      const userId = Number.parseInt(String(key), 10);
      if (!Number.isFinite(userId) || userId <= 0) {
        continue;
      }
      const label = String(value || "").trim() || `User #${userId}`;
      if (!deduped.has(userId)) {
        deduped.set(userId, label);
      }
    }
    return Array.from(deduped.entries())
      .map(([id, label]) => ({ id, label }))
      .sort((left, right) => left.label.localeCompare(right.label));
  }, [adminUsers, snapshotPayload, user]);

  const cycleOptions = useMemo(() => {
    const ownerScopedCycles =
      selectedOwnerIds.length > 0
        ? sessionCycles.filter((cycle) => {
            const ownerId = Number(cycle.owner_manager_id);
            return Number.isFinite(ownerId) && ownerId > 0 && selectedOwnerIds.includes(ownerId);
          })
        : sessionCycles;
    const deduped = new Map<number, { label: string; isActive: boolean }>();
    for (const cycle of ownerScopedCycles) {
      const cycleIdValue = Number(cycle.id);
      if (!Number.isFinite(cycleIdValue) || cycleIdValue <= 0) {
        continue;
      }
      const period = cyclePeriodLabel(cycle);
      const title = String(cycle.title || "").trim() || `Cycle ${cycleIdValue}`;
      deduped.set(cycleIdValue, {
        label: period ? `${title} (${period})` : title,
        isActive: Boolean(cycle.is_active),
      });
    }
    if (selectedOwnerIds.length === 0 && resolvedCycle?.id && !deduped.has(resolvedCycle.id)) {
      const period = cyclePeriodLabel(resolvedCycle);
      const title = String(resolvedCycle.title || "").trim() || `Cycle ${resolvedCycle.id}`;
      deduped.set(resolvedCycle.id, {
        label: period ? `${title} (${period})` : title,
        // The resolved cycle is what the workspace is actually showing; treat
        // it as selectable even when its active flag is unknown.
        isActive: true,
      });
    }
    return Array.from(deduped.entries())
      .map(([id, value]) => ({ id, label: value.label, isActive: value.isActive }))
      .sort((left, right) => right.id - left.id);
  }, [resolvedCycle, selectedOwnerIds, sessionCycles]);

  const sidebarItems = useMemo(() => {
    if (isAdmin) {
      return SIDEBAR_ITEMS;
    }
    if (isManager) {
      // Managers get a dedicated Cycles panel (per-manager active cycles).
      return [
        ...SIDEBAR_ITEMS.filter((item) => item.mode !== "admin"),
        { id: "admin", label: "Cycles", mode: "admin", path: "/admin" },
      ];
    }
    return SIDEBAR_ITEMS.filter((item) => item.mode !== "admin");
  }, [isAdmin, isManager]);

  return { ownerFilterOptions, cycleOptions, sidebarItems };
}
