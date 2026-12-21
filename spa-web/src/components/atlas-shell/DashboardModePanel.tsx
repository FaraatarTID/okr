"use client";

import dynamic from "next/dynamic";
import type { ComponentProps } from "react";

import type { AuthUser } from "@/lib/api";
import type DashboardLeadershipPanelComponent from "@/components/atlas-shell/DashboardLeadershipPanel";
import type useAtlasViewData from "@/components/atlas-shell/useAtlasViewData";
import type useDashboardMetrics from "@/components/atlas-shell/useDashboardMetrics";
import type useLeadershipInsights from "@/components/atlas-shell/useLeadershipInsights";
import type { TimelineStatusCounts } from "@/components/atlas-shell/useTimelineRows";
import { formatSignedDelta } from "@/components/atlas-shell/shellAnalyticsUtils";

function PanelLoading() {
  return (
    <div role="status" className="panel" style={{ padding: "0.8rem", marginTop: "0.6rem" }}>
      Loading workspace panel…
    </div>
  );
}

const DashboardLeadershipPanel = dynamic<
  ComponentProps<typeof DashboardLeadershipPanelComponent>
>(() => import("@/components/atlas-shell/DashboardLeadershipPanel"), {
  loading: PanelLoading,
});

type DashboardModePanelProps = {
  cycleLabel: string;
  rollup: ReturnType<typeof useAtlasViewData>["rollup"];
  dashboard: ReturnType<typeof useDashboardMetrics>;
  timelineStatusCounts: TimelineStatusCounts;
  timelineRowCount: number;
  timelineTaskCount: number;
  timelineLogCount: number;
  leadership: ReturnType<typeof useLeadershipInsights>;
  canViewLeadership: boolean;
  parsedCycleId: number | null;
  user: AuthUser;
};

export default function DashboardModePanel({
  cycleLabel,
  rollup,
  dashboard,
  timelineStatusCounts,
  timelineRowCount,
  timelineTaskCount,
  timelineLogCount,
  leadership,
  canViewLeadership,
  parsedCycleId,
  user,
}: DashboardModePanelProps) {
  const {
    dashboardCompletionPct,
    dashboardRiskPressurePct,
    dashboardFocusMinutes30d,
    dashboardAvgDailyFocus30d,
    dashboardTopTasks,
    dashboardAtRiskRows,
    dashboardTrendDeltas,
    dashboardOwnerLoad,
    dashboardRiskDrilldown,
  } = dashboard;
  const {
    leadershipMetrics,
    leadershipPending,
    leadershipError,
    teamCoachPending,
    teamCoachError,
    teamCoachSummary,
    strategyPulsePending,
    strategyPulseError,
    strategyPulseSummary,
  } = leadership;

  return (
    <>
      <div className="report-card-grid" style={{ marginTop: "0.45rem" }}>
        <article className="report-metric-card">
          <p className="kicker" style={{ margin: 0 }}>Cycle</p>
          <strong>{cycleLabel}</strong>
          <span>Current planning and delivery window</span>
        </article>
        <article className="report-metric-card">
          <p className="kicker" style={{ margin: 0 }}>Execution Completion</p>
          <strong>{dashboardCompletionPct}%</strong>
          <div className="report-progress-track" aria-hidden="true">
            <span className="report-progress-fill" style={{ width: `${dashboardCompletionPct}%` }} />
          </div>
          <span>
            {timelineStatusCounts.done}/{timelineRowCount || 0} cycle initiatives done
          </span>
        </article>
        <article className="report-metric-card">
          <p className="kicker" style={{ margin: 0 }}>Risk Pressure</p>
          <strong>{dashboardRiskPressurePct}%</strong>
          <div className="report-progress-track" aria-hidden="true">
            <span className="report-progress-fill risk" style={{ width: `${dashboardRiskPressurePct}%` }} />
          </div>
          <span>
            {Math.round(Number(leadershipMetrics?.at_risk_count || 0))} at-risk KRs
          </span>
        </article>
        <article className="report-metric-card">
          <p className="kicker" style={{ margin: 0 }}>Focus Velocity (30d)</p>
          <strong>{dashboardFocusMinutes30d} min</strong>
          <span>{dashboardAvgDailyFocus30d} min/day average</span>
        </article>
        {rollup ? (
          <article className="report-metric-card">
            <p className="kicker" style={{ margin: 0 }}>Program Structure</p>
            <strong>
              {rollup.goals}G / {rollup.objectives}O / {rollup.keyResults}KR
            </strong>
            <span>{rollup.initiatives} initiatives in hierarchy</span>
          </article>
        ) : null}
        <article className="report-metric-card">
          <p className="kicker" style={{ margin: 0 }}>Initiative Throughput</p>
          <strong>{timelineTaskCount}</strong>
          <span>{timelineLogCount} work sessions in last 30 days</span>
        </article>
      </div>

      <div className="report-three-col" style={{ marginTop: "0.55rem" }}>
        <section className="report-panel">
          <div className="report-panel-head">
            <h3>Trend Deltas (Last 15d vs Prior 15d)</h3>
          </div>
          <div className="report-list">
            <article className="report-list-row compact">
              <strong>Focus Minutes</strong>
              <span>
                {dashboardTrendDeltas.recentMinutes} vs {dashboardTrendDeltas.previousMinutes} min
              </span>
              <span
                className={`delta-pill ${
                  dashboardTrendDeltas.minuteDelta > 0
                    ? "positive"
                    : dashboardTrendDeltas.minuteDelta < 0
                      ? "negative"
                      : "neutral"
                }`}
              >
                {formatSignedDelta(dashboardTrendDeltas.minuteDelta)} min
                {dashboardTrendDeltas.minuteDeltaPct !== null
                  ? ` (${formatSignedDelta(dashboardTrendDeltas.minuteDeltaPct)}%)`
                  : ""}
              </span>
            </article>
            <article className="report-list-row compact">
              <strong>Work Sessions</strong>
              <span>
                {dashboardTrendDeltas.recentSessions} vs {dashboardTrendDeltas.previousSessions} sessions
              </span>
              <span
                className={`delta-pill ${
                  dashboardTrendDeltas.sessionDelta > 0
                    ? "positive"
                    : dashboardTrendDeltas.sessionDelta < 0
                      ? "negative"
                      : "neutral"
                }`}
              >
                {formatSignedDelta(dashboardTrendDeltas.sessionDelta)} sessions
              </span>
            </article>
            <article className="report-list-row compact">
              <strong>Done Initiatives</strong>
              <span>
                {dashboardTrendDeltas.recentDone} vs {dashboardTrendDeltas.previousDone} initiatives
              </span>
              <span
                className={`delta-pill ${
                  dashboardTrendDeltas.doneDelta > 0
                    ? "positive"
                    : dashboardTrendDeltas.doneDelta < 0
                      ? "negative"
                      : "neutral"
                }`}
              >
                {formatSignedDelta(dashboardTrendDeltas.doneDelta)} initiatives
              </span>
            </article>
          </div>
          <div className="report-status-grid" style={{ marginTop: "0.45rem" }}>
            <div className="status-chip done">Done: {timelineStatusCounts.done}</div>
            <div className="status-chip in-progress">In Progress: {timelineStatusCounts.inProgress}</div>
            <div className="status-chip todo">Todo: {timelineStatusCounts.todo}</div>
            <div className="status-chip blocked">Blocked: {timelineStatusCounts.blocked}</div>
            <div className="status-chip overdue">Overdue: {timelineStatusCounts.overdue}</div>
          </div>
        </section>

        <section className="report-panel">
          <div className="report-panel-head">
            <h3>Owner Load</h3>
          </div>
          <div className="report-list">
            {dashboardOwnerLoad.length ? (
              dashboardOwnerLoad.map((row) => (
                <article key={row.owner} className="report-list-row compact">
                  <strong>{row.owner}</strong>
                  <span>
                    Active {row.active} • Done {row.completed} • Total {row.total}
                  </span>
                  <span>Blocked {row.blocked} • Overdue {row.overdue}</span>
                  <span className="muted">Pressure score: {row.pressureScore}</span>
                </article>
              ))
            ) : (
              <p className="report-empty">No owner load data available.</p>
            )}
          </div>
        </section>

        <section className="report-panel">
          <div className="report-panel-head">
            <h3>Top Focus Areas (30d)</h3>
          </div>
          <div className="report-list">
            {dashboardTopTasks.map((row) => (
              <article key={`${row.taskId || "none"}-${row.title}`} className="report-list-row compact">
                <strong>{row.title}</strong>
                <span>
                  {row.minutes} min in {row.sessions} sessions
                </span>
              </article>
            ))}
            {!timelineLogCount ? (
              <p className="report-empty">No focus logs captured in the last 30 days.</p>
            ) : null}
          </div>
        </section>
      </div>

      <section className="report-panel" style={{ marginTop: "0.55rem" }}>
        <div className="report-panel-head">
          <h3>Risk Drill-Down</h3>
        </div>
        <div className="risk-grid">
          {dashboardRiskDrilldown.length ? (
            dashboardRiskDrilldown.map((row) => (
              <article key={row.key} className="risk-card">
                <p className="kicker" style={{ margin: 0 }}>Key Result</p>
                <strong>{row.title}</strong>
                <p className="risk-detail">{row.reason}</p>
                <div className="risk-meta">
                  <span>Owner: {row.owner}</span>
                  {row.deadline ? <span>Deadline: {row.deadline}</span> : null}
                  {row.confidence !== null ? <span>Confidence: {Math.round(row.confidence)}/10</span> : null}
                  {row.riskScore !== null ? <span>Risk score: {Math.round(row.riskScore)}</span> : null}
                  {row.lagDays !== null ? <span>Check-in lag: {Math.round(row.lagDays)}d</span> : null}
                </div>
              </article>
            ))
          ) : (
            <p className="report-empty">No KR-level risk signals found in the latest snapshot.</p>
          )}
        </div>
        {dashboardAtRiskRows.length && !dashboardRiskDrilldown.length ? (
          <div className="report-list" style={{ marginTop: "0.45rem" }}>
            {dashboardAtRiskRows.map((row) => (
              <article key={`${row.title}-${row.owner}`} className="report-list-row">
                <strong>{row.title}</strong>
                <span>{row.reason}</span>
                <span className="muted">Owner: {row.owner}</span>
              </article>
            ))}
          </div>
        ) : null}
      </section>

      <DashboardLeadershipPanel
        canViewLeadership={canViewLeadership}
        leadershipPending={leadershipPending}
        teamCoachPending={teamCoachPending}
        strategyPulsePending={strategyPulsePending}
        parsedCycleId={parsedCycleId}
        leadershipError={leadershipError}
        teamCoachError={teamCoachError}
        strategyPulseError={strategyPulseError}
        leadershipMetrics={leadershipMetrics}
        teamCoachSummary={teamCoachSummary}
        strategyPulseSummary={strategyPulseSummary}
        onRefreshMetrics={() => {
          void leadership.loadLeadershipMetricsSnapshot(user);
        }}
        onGenerateTeamCoach={() => {
          void leadership.handleGenerateTeamCoachSummary();
        }}
        onGenerateStrategyPulse={() => {
          void leadership.handleGenerateStrategyPulseSummary();
        }}
      />
    </>
  );
}
