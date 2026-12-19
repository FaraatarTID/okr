import { describe, expect, it } from "vitest";

import { buildAtlasIndexFromSnapshot } from "@/lib/atlas";
import type { AtlasSnapshotResponse } from "@/lib/atlas";

function canonicalSnapshot(): AtlasSnapshotResponse {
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
                    title: "Initiative",
                    description: "",
                    effort_ratio: 40,
                    deadline: null,
                    timer_started_at: null,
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

describe("buildAtlasIndexFromSnapshot", () => {
  it("uses effort_ratio for canonical initiatives while KR progress stays outcome-based", () => {
    const { index, roots } = buildAtlasIndexFromSnapshot(canonicalSnapshot());

    expect(roots).toEqual(["goal_1"]);
    expect(index["initiative_4"]?.progress).toBe(40);
    expect(index["key_result_3"]?.progress).toBe(50);
    expect(index["goal_1"]?.progress).toBe(50);
  });

  it("accepts legacy tasks payloads and legacy progress mirrors", () => {
    const snapshot = canonicalSnapshot();
    const keyResult = snapshot.goals[0]!.objectives[0]!.key_results[0]!;
    const initiative = keyResult.initiatives![0]!;
    delete keyResult.initiatives;
    keyResult.tasks = [{ ...initiative, progress: initiative.effort_ratio }];
    delete (keyResult.tasks[0] as { effort_ratio?: number }).effort_ratio;

    const { index } = buildAtlasIndexFromSnapshot(snapshot);

    expect(index["initiative_4"]?.progress).toBe(40);
  });
});
