import { renderHook } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import type {
  AuthUser,
  CycleSummary,
  ReadQueryUser,
} from "@/lib/api";
import type { AtlasSnapshotResponse } from "@/lib/atlas";
import { SIDEBAR_ITEMS } from "@/components/atlas-shell/navigation";
import useShellOptions from "@/components/atlas-shell/useShellOptions";

const user: AuthUser = {
  id: 5,
  username: "me",
  display_name: "Me Myself",
  role: "member",
};

function cycles(): CycleSummary[] {
  return [
    { id: 11, title: "Cycle Eleven", is_active: false, owner_manager_id: 7 },
    { id: 12, title: "Cycle Twelve", is_active: true, owner_manager_id: 8 },
    { id: 13, title: "Cycle Thirteen", is_active: true, owner_manager_id: 7 },
  ] as unknown as CycleSummary[];
}

const snapshot = {
  goals: [],
  users_map: { "5": "Snapshot Me", "6": "Snapshot User" },
} as AtlasSnapshotResponse;

function renderOptions(
  overrides: Partial<Parameters<typeof useShellOptions>[0]> = {},
) {
  return renderHook(() =>
    useShellOptions({
      user,
      isAdmin: false,
      isManager: false,
      adminUsers: [] as ReadQueryUser[],
      snapshotPayload: snapshot,
      selectedOwnerIds: [],
      sessionCycles: cycles(),
      resolvedCycle: null,
      ...overrides,
    }),
  );
}

describe("useShellOptions", () => {
  it("dedupes owner options by role, admin list, and snapshot users map", () => {
    const { result } = renderOptions({
      adminUsers: [
        { id: 7, username: "manager7", display_name: "Manager Seven", role: "manager" },
        { id: 5, username: "me", display_name: "Me From Admin", role: "member" },
      ],
    });

    expect(result.current.ownerFilterOptions).toEqual([
      { id: 7, label: "Manager Seven" },
      { id: 5, label: "Me From Admin" },
      { id: 6, label: "Snapshot User" },
    ]);
  });

  it("scopes cycle options to selected owners and sorts newest first", () => {
    const { result } = renderOptions({ selectedOwnerIds: [7] });

    expect(result.current.cycleOptions).toEqual([
      { id: 13, label: "Cycle Thirteen", isActive: true },
      { id: 11, label: "Cycle Eleven", isActive: false },
    ]);
  });

  it("adds the resolved cycle when no owner filter is active", () => {
    const { result } = renderOptions({
      resolvedCycle: { id: 14, title: "Resolved Cycle", is_active: false },
    });

    expect(result.current.cycleOptions.map((option) => option.id)).toEqual([14, 13, 12, 11]);
    expect(result.current.cycleOptions[0]).toEqual({
      id: 14,
      label: "Resolved Cycle",
      isActive: true,
    });
  });

  it("varies sidebar items by role while giving managers a Cycles entry", () => {
    const member = renderOptions();
    expect(member.result.current.sidebarItems.some((item) => item.mode === "admin")).toBe(false);

    const admin = renderOptions({ isAdmin: true });
    expect(admin.result.current.sidebarItems).toEqual(SIDEBAR_ITEMS);

    const manager = renderOptions({ isManager: true });
    const managerAdminItem = manager.result.current.sidebarItems.find(
      (item) => item.mode === "admin",
    );
    expect(managerAdminItem).toMatchObject({ label: "Cycles", mode: "admin" });
    expect(manager.result.current.sidebarItems).toHaveLength(SIDEBAR_ITEMS.length);
  });
});
