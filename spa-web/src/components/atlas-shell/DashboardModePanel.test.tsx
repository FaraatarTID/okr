import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

vi.mock("next/dynamic", () => ({
  default: () => function MockDynamicPanel() {
    return null;
  },
}));

import DashboardModePanel from "@/components/atlas-shell/DashboardModePanel";
import type { AuthUser, LeadershipMetricsResponse } from "@/lib/api";
import type useDashboardMetrics from "@/components/atlas-shell/useDashboardMetrics";
import type useLeadershipInsights from "@/components/atlas-shell/useLeadershipInsights";

const user: AuthUser = {
  id: 1,
  username: "alice",
  display_name: "Alice",
  role: "manager",
};

function dashboard() {
  return {
    dashboardCompletionPct: 50,
    dashboardRiskPressurePct: 25,
    dashboardFocusMinutes30d: 90,
    dashboardAvgDailyFocus30d: 3,
    dashboardTopTasks: [{ taskId: 4, title: "Deep work", minutes: 90, sessions: 2 }],
    dashboardAtRiskRows: [],
    dashboardTrendDeltas: {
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
    },
    dashboardOwnerLoad: [
      {
        owner: "Alice",
        total: 2,
        active: 1,
        blocked: 0,
        overdue: 0,
        completed: 1,
        pressureScore: 2,
      },
    ],
    dashboardRiskDrilldown: [
      {
        key: "9",
        title: "KR At Risk",
        owner: "alice",
        reason: "Trajectory off track",
        confidence: 8,
        riskScore: 70,
        deadline: "",
        lagDays: 2,
      },
    ],
  } as unknown as ReturnType<typeof useDashboardMetrics>;
}

function leadership() {
  return {
    leadershipMetrics: {
      total_krs: 4,
      at_risk_count: 1,
      at_risk: [],
    } as LeadershipMetricsResponse,
    leadershipPending: false,
    leadershipError: "",
    teamCoachPending: false,
    teamCoachError: "",
    teamCoachSummary: null,
    strategyPulsePending: false,
    strategyPulseError: "",
    strategyPulseSummary: null,
    loadLeadershipMetricsSnapshot: vi.fn().mockResolvedValue(undefined),
    handleGenerateTeamCoachSummary: vi.fn().mockResolvedValue(undefined),
    handleGenerateStrategyPulseSummary: vi.fn().mockResolvedValue(undefined),
  } as unknown as ReturnType<typeof useLeadershipInsights>;
}

function renderDashboard() {
  return render(
    <DashboardModePanel
      cycleLabel="Q1 2026"
      rollup={{ goals: 1, objectives: 1, keyResults: 1, initiatives: 1, tasks: 1 }}
      dashboard={dashboard()}
      timelineStatusCounts={{ todo: 0, inProgress: 0, done: 1, blocked: 1, overdue: 1 }}
      timelineRowCount={2}
      timelineTaskCount={2}
      timelineLogCount={2}
      leadership={leadership()}
      canViewLeadership={false}
      parsedCycleId={12}
      user={user}
    />,
  );
}

describe("DashboardModePanel", () => {
  it("renders the dashboard metric cards and report panels", () => {
    renderDashboard();

    expect(screen.getByText("Q1 2026")).toBeTruthy();
    expect(screen.getByText("50%")).toBeTruthy();
    expect(screen.getByText("25%")).toBeTruthy();
    expect(screen.getByText("1/2 cycle initiatives done")).toBeTruthy();
    expect(screen.getByText("90 min")).toBeTruthy();
    expect(screen.getByText("3 min/day average")).toBeTruthy();
    expect(screen.getByText("1G / 1O / 1KR")).toBeTruthy();
    expect(screen.getByText("2 work sessions in last 30 days")).toBeTruthy();
    expect(screen.getByText("Deep work")).toBeTruthy();
    expect(screen.getByText("KR At Risk")).toBeTruthy();
    expect(screen.getByText("Trajectory off track")).toBeTruthy();
    expect(screen.getByText("Alice")).toBeTruthy();
    expect(screen.getByText(/Pressure score: 2/)).toBeTruthy();
  });

  it("uses the leadership metrics at-risk count in the risk card", () => {
    const panel = leadership();
    const { rerender } = render(
      <DashboardModePanel
        cycleLabel="Q1 2026"
        rollup={null}
        dashboard={dashboard()}
        timelineStatusCounts={{ todo: 0, inProgress: 0, done: 1, blocked: 1, overdue: 1 }}
        timelineRowCount={2}
        timelineTaskCount={2}
        timelineLogCount={2}
        leadership={panel}
        canViewLeadership={false}
        parsedCycleId={12}
        user={user}
      />,
    );

    expect(screen.getByText(/1 at-risk KRs/)).toBeTruthy();

    rerender(
      <DashboardModePanel
        cycleLabel="Q1 2026"
        rollup={null}
        dashboard={dashboard()}
        timelineStatusCounts={{ todo: 0, inProgress: 0, done: 1, blocked: 1, overdue: 1 }}
        timelineRowCount={2}
        timelineTaskCount={2}
        timelineLogCount={2}
        leadership={{
          ...panel,
          leadershipMetrics: { total_krs: 4, at_risk_count: 3, at_risk: [] },
        }}
        canViewLeadership={false}
        parsedCycleId={12}
        user={user}
      />,
    );

    expect(screen.getByText(/3 at-risk KRs/)).toBeTruthy();
  });
});
