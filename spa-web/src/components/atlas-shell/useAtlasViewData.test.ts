import { renderHook } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import type { AtlasSnapshotResponse } from "@/lib/atlas";
import useAtlasViewData from "@/components/atlas-shell/useAtlasViewData";

function snapshot(): AtlasSnapshotResponse {
  return {
    goals: [
      {
        id: 1,
        title: "Goal",
        description: "",
        progress: 50,
        owner_id: 10,
        objectives: [
          {
            id: 2,
            title: "Objective",
            description: "",
            progress: 50,
            key_results: [
              {
                id: 3,
                title: "KR",
                description: "",
                progress: 50,
                initiatives: [
                  {
                    id: 4,
                    title: "Initiative Alpha",
                    description: "",
                    effort_ratio: 40,
                    deadline: null,
                    timer_started_at: "2026-01-02T03:04:05Z",
                    status: "IN_PROGRESS",
                    total_time_spent: 20,
                    estimated_minutes: 50,
                    assignee_id: 10,
                  },
                ],
              },
            ],
          },
        ],
      },
    ],
    users_map: { "10": "Alice" },
  };
}

function renderViewData(
  overrides: Partial<Parameters<typeof useAtlasViewData>[0]> = {},
) {
  return renderHook(() =>
    useAtlasViewData({
      snapshotPayload: snapshot(),
      lens: "list",
      nodeQuery: "",
      selectedRef: "objective_2",
      focusTaskRef: "initiative_4",
      ...overrides,
    }),
  );
}

describe("useAtlasViewData", () => {
  it("derives the index, rollup, scope refs, and selection metadata", () => {
    const { result } = renderViewData();

    expect(result.current.atlasRuntime?.roots).toEqual(["goal_1"]);
    expect(result.current.rollup).toMatchObject({
      goals: 1,
      objectives: 1,
      keyResults: 1,
      initiatives: 1,
    });
    expect(result.current.allScopeRefs).toEqual([
      "goal_1",
      "objective_2",
      "key_result_3",
      "initiative_4",
    ]);
    expect(result.current.taskRefs).toEqual(["initiative_4"]);
    expect(result.current.selectedMeta?.id).toBe(2);
    expect(result.current.focusTaskMeta?.id).toBe(4);
    expect(result.current.focusTaskStartedAt).toBe("2026-01-02T03:04:05Z");
  });

  it("filters by node query and derives create context from the selected path", () => {
    const { result } = renderViewData({ nodeQuery: "alpha" });

    expect(result.current.filteredRefs).toEqual(["initiative_4"]);
    expect(result.current.createContext).toEqual({
      goalId: 1,
      objectiveId: 2,
      keyResultId: null,
    });
  });

  it("returns empty derived values without a snapshot", () => {
    const { result } = renderViewData({ snapshotPayload: null });

    expect(result.current.atlasRuntime).toBeNull();
    expect(result.current.rollup).toBeNull();
    expect(result.current.allScopeRefs).toEqual([]);
    expect(result.current.taskRefs).toEqual([]);
    expect(result.current.filteredRefs).toEqual([]);
    expect(result.current.selectedMeta).toBeNull();
    expect(result.current.focusTaskMeta).toBeNull();
    expect(result.current.focusTaskStartedAt).toBe("");
    expect(result.current.createContext).toEqual({
      goalId: null,
      objectiveId: null,
      keyResultId: null,
    });
  });
});
