import { renderHook } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import type { AtlasSnapshotResponse } from "@/lib/atlas";
import useTimelineRows from "@/components/atlas-shell/useTimelineRows";
import type { TimelineTaskRead } from "@/components/atlas-shell/useAtlasModeData";

const DAY_MS = 24 * 60 * 60 * 1000;

function isoFromNow(days: number): string {
  return new Date(Date.now() + days * DAY_MS).toISOString();
}

function tasks(): TimelineTaskRead[] {
  return [
    {
      id: 1,
      title: "Done initiative",
      status: "DONE",
      progress: 100,
      start_date: isoFromNow(-3),
      deadline: isoFromNow(1),
      assignee_id: 10,
      key_result: {
        title: "KR One",
        objective: { title: "Objective One", goal: { title: "Goal One" } },
      },
    },
    {
      id: 2,
      title: "Blocked initiative",
      status: "BLOCKED",
      progress: 50,
      start_date: isoFromNow(-6),
      deadline: isoFromNow(-4),
      assignee_id: 10,
      key_result: {
        title: "KR Two",
        objective: { title: "Objective Two", goal: { title: "Goal Two" } },
      },
    },
    {
      id: 3,
      title: "Invalid initiative",
      status: "TODO",
      progress: 0,
      start_date: null,
      deadline: null,
      assignee_id: null,
    },
  ] as unknown as TimelineTaskRead[];
}

function renderRows(
  overrides: Partial<Parameters<typeof useTimelineRows>[0]> = {},
) {
  return renderHook(() =>
    useTimelineRows({
      timelineTasks: tasks(),
      snapshotPayload: {
        goals: [],
        users_map: { "10": "Alice" },
      } as AtlasSnapshotResponse,
      timelineQuery: "",
      timelineStatusFilter: "all",
      ...overrides,
    }),
  );
}

describe("useTimelineRows", () => {
  it("builds sorted rows, status counts, overdue flags, and a padded window", () => {
    const { result } = renderRows();

    expect(result.current.timelineRows).toHaveLength(2);
    expect(result.current.timelineRows.map((row) => row.id)).toEqual([2, 1]);
    expect(result.current.timelineRows[0]).toMatchObject({
      title: "Blocked initiative",
      status: "BLOCKED",
      assigneeName: "Alice",
      keyResultTitle: "KR Two",
      objectiveTitle: "Objective Two",
      goalTitle: "Goal Two",
      isOverdue: true,
    });
    expect(result.current.timelineRows[1]).toMatchObject({
      title: "Done initiative",
      status: "DONE",
      isProjectedEnd: false,
    });
    expect(result.current.timelineStatusCounts).toEqual({
      todo: 0,
      inProgress: 0,
      done: 1,
      blocked: 1,
      overdue: 1,
    });
    expect(result.current.timelineWindow?.start.getTime()).toBeLessThan(
      result.current.timelineRows[0].startAt.getTime(),
    );
    expect(result.current.timelineWindow?.end.getTime()).toBeGreaterThan(
      result.current.timelineRows[1].endAt.getTime(),
    );
  });

  it("filters rows by status and composite text query", () => {
    const { result } = renderRows({
      timelineStatusFilter: "overdue",
      timelineQuery: "alice",
    });

    expect(result.current.timelineRowsFiltered.map((row) => row.id)).toEqual([2]);
  });

  it("returns empty rows without tasks", () => {
    const { result } = renderRows({ timelineTasks: [], timelineQuery: "x" });

    expect(result.current.timelineRows).toEqual([]);
    expect(result.current.timelineRowsFiltered).toEqual([]);
    expect(result.current.timelineWindow).toBeNull();
    expect(result.current.timelineStatusCounts).toEqual({
      todo: 0,
      inProgress: 0,
      done: 0,
      blocked: 0,
      overdue: 0,
    });
  });
});
