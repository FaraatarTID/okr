import { renderHook } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import type { LeadershipMetricsResponse } from "@/lib/api";
import useDashboardMetrics from "@/components/atlas-shell/useDashboardMetrics";
import type { TimelineRow } from "@/components/atlas-shell/useTimelineRows";
import type { WorkLogRead } from "@/components/atlas-shell/useAtlasModeData";

const DAY_MS = 24 * 60 * 60 * 1000;

function daysAgo(days: number): Date {
  return new Date(Date.now() - days * DAY_MS);
}

function timelineRow(overrides: Partial<TimelineRow>): TimelineRow {
  return {
    id: 1,
    title: "Row",
    status: "IN_PROGRESS",
    progress: 0,
    assigneeName: "Alice",
    keyResultTitle: "",
    objectiveTitle: "",
    goalTitle: "",
    startAt: daysAgo(1),
    endAt: daysAgo(-1),
    isProjectedEnd: false,
    isOverdue: false,
    ...overrides,
  };
}

function renderMetrics(
  overrides: Partial<Parameters<typeof useDashboardMetrics>[0]> = {},
) {
  const timelineRows = [
    timelineRow({ id: 1, status: "DONE", startAt: daysAgo(1) }),
    timelineRow({
      id: 2,
      status: "BLOCKED",
      assigneeName: "Bob",
      isOverdue: true,
      startAt: daysAgo(5),
    }),
  ];
  const timelineLogs = [
    {
      id: 1,
      task: { title: "Alpha" },
      start_time: daysAgo(1).toISOString(),
      duration_minutes: 60,
    },
    {
      id: 2,
      task: { title: "Beta" },
      start_time: daysAgo(20).toISOString(),
      duration_minutes: 30,
    },
  ] as unknown as WorkLogRead[];
  const leadershipMetrics = {
    total_krs: 4,
    at_risk_count: 1,
    at_risk: [
      {
        id: 9,
        title: "KR At Risk",
        owner_username: "alice",
        reason: "Trajectory off track",
        confidence: 6,
        risk_score: 72,
        days_since_last_checkin: 4,
      },
    ],
  } as unknown as LeadershipMetricsResponse;
  return renderHook(() =>
    useDashboardMetrics({
      timelineRows,
      timelineStatusCounts: {
        todo: 0,
        inProgress: 0,
        done: 1,
        blocked: 1,
        overdue: 1,
      },
      timelineLogs,
      leadershipMetrics,
      ...overrides,
    }),
  );
}

describe("useDashboardMetrics", () => {
  it("derives completion, risk pressure, focus totals, and trend deltas", () => {
    const { result } = renderMetrics();

    expect(result.current.dashboardCompletionPct).toBe(50);
    expect(result.current.dashboardRiskPressurePct).toBe(25);
    expect(result.current.dashboardFocusMinutes30d).toBe(90);
    expect(result.current.dashboardAvgDailyFocus30d).toBe(3);
    expect(result.current.dashboardTopTasks.map((row) => row.title)).toEqual([
      "Alpha",
      "Beta",
    ]);
    expect(result.current.dashboardTrendDeltas).toMatchObject({
      recentMinutes: 60,
      previousMinutes: 30,
      recentSessions: 1,
      previousSessions: 1,
      recentDone: 1,
      previousDone: 0,
      minuteDelta: 30,
      sessionDelta: 0,
      doneDelta: 1,
      minuteDeltaPct: 100,
    });
  });

  it("derives owner load and risk drilldown rows", () => {
    const { result } = renderMetrics();

    const aliceLoad = result.current.dashboardOwnerLoad.find((row) => row.owner === "Alice");
    const bobLoad = result.current.dashboardOwnerLoad.find((row) => row.owner === "Bob");
    expect(aliceLoad).toMatchObject({
      total: 1,
      active: 0,
      completed: 1,
      pressureScore: 0,
    });
    expect(bobLoad).toMatchObject({
      total: 1,
      active: 1,
      blocked: 1,
      overdue: 1,
      pressureScore: 7,
    });
    expect(result.current.dashboardRiskDrilldown[0]).toMatchObject({
      key: "9",
      title: "KR At Risk",
      owner: "alice",
      reason: "Trajectory off track",
      confidence: 6,
      riskScore: 72,
      lagDays: 4,
    });
    expect(result.current.dashboardAtRiskRows[0]).toMatchObject({
      title: "KR At Risk",
      owner: "alice",
      reason: "Trajectory off track",
    });
  });

  it("handles empty inputs without divide-by-zero values", () => {
    const { result } = renderMetrics({
      timelineRows: [],
      timelineStatusCounts: {
        todo: 0,
        inProgress: 0,
        done: 0,
        blocked: 0,
        overdue: 0,
      },
      timelineLogs: [],
      leadershipMetrics: null,
    });

    expect(result.current.dashboardCompletionPct).toBe(0);
    expect(result.current.dashboardRiskPressurePct).toBe(0);
    expect(result.current.dashboardFocusMinutes30d).toBe(0);
    expect(result.current.dashboardAvgDailyFocus30d).toBe(0);
    expect(result.current.dashboardTopTasks).toEqual([]);
    expect(result.current.dashboardAtRiskRows).toEqual([]);
    expect(result.current.dashboardOwnerLoad).toEqual([]);
    expect(result.current.dashboardRiskDrilldown).toEqual([]);
  });
});
