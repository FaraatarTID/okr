import { renderHook } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import useModeMetrics from "@/components/atlas-shell/useModeMetrics";
import type {
  KeyResultRead,
  WeeklyPlanRead,
  WorkLogRead,
} from "@/components/atlas-shell/useAtlasModeData";

function localIso(hour: number, minute = 0): string {
  return new Date(2026, 2, 2, hour, minute).toISOString();
}

const dailyLogs = [
  {
    id: 1,
    task: { title: "Alpha" },
    summary: "Deep work",
    start_time: localIso(9),
    duration_minutes: 60,
  },
  {
    id: 2,
    task: { title: "Beta" },
    summary: "Light work",
    start_time: localIso(14),
    duration_minutes: 30,
  },
] as unknown as WorkLogRead[];

function renderMetrics(
  overrides: Partial<Parameters<typeof useModeMetrics>[0]> = {},
) {
  return renderHook(() =>
    useModeMetrics({
      dailyLogQuery: "",
      dailyLogs,
      weeklyLogs: dailyLogs,
      weeklyPlanData: {
        priority_1: "First priority",
        priority_2: "Second priority",
        priority_3: "",
      } as WeeklyPlanRead,
      ritualKrs: [{ id: 1 }, { id: 2 }] as KeyResultRead[],
      ritualCheckInMessage: { 1: "Checked in" },
      ...overrides,
    }),
  );
}

describe("useModeMetrics", () => {
  it("derives daily query, totals, deep work share, and time bands", () => {
    const { result } = renderMetrics({ dailyLogQuery: "alpha" });

    expect(result.current.dailyLogsFiltered.map((row) => row.id)).toEqual([1]);
    expect(result.current.dailyTotalMinutes).toBe(60);
    expect(result.current.dailyAverageMinutes).toBe(60);
    expect(result.current.dailyDeepWorkShare).toBe(100);
    expect(result.current.dailyTopTasks[0]).toMatchObject({ title: "Alpha", minutes: 60 });
    expect(result.current.dailyTimeBands).toEqual({
      morning: 60,
      afternoon: 0,
      evening: 0,
    });
  });

  it("derives weekly metrics, priority coverage, and ritual submission count", () => {
    const { result } = renderMetrics();

    expect(result.current.weeklyTotalMinutes).toBe(90);
    expect(result.current.weeklyAverageMinutes).toBe(45);
    expect(result.current.weeklyTopTasks.map((row) => row.title)).toEqual(["Alpha", "Beta"]);
    expect(result.current.weeklyPriorityCoverage).toEqual({
      filled: 2,
      total: 3,
      pct: 67,
    });
    expect(result.current.ritualSubmittedCount).toBe(1);
    expect(result.current.dailyTimeBands).toEqual({
      morning: 60,
      afternoon: 30,
      evening: 0,
    });
  });
});
