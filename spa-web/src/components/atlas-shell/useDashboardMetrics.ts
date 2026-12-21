"use client";

import { useMemo } from "react";

import type { LeadershipMetricsResponse } from "@/lib/api";
import type { WorkLogRead } from "@/components/atlas-shell/useAtlasModeData";
import type {
  TimelineRow,
  TimelineStatusCounts,
} from "@/components/atlas-shell/useTimelineRows";
import { parseDateOrNull } from "@/components/atlas-shell/shellDateUtils";
import {
  asRecord,
  groupLogsByTask,
  parseNumberOrNull,
  sumLogMinutes,
} from "@/components/atlas-shell/shellAnalyticsUtils";

type UseDashboardMetricsInput = {
  timelineRows: TimelineRow[];
  timelineStatusCounts: TimelineStatusCounts;
  timelineLogs: WorkLogRead[];
  leadershipMetrics: LeadershipMetricsResponse | null;
};

export default function useDashboardMetrics({
  timelineRows,
  timelineStatusCounts,
  timelineLogs,
  leadershipMetrics,
}: UseDashboardMetricsInput) {
  const dashboardCompletionPct = useMemo(() => {
    const total = timelineRows.length;
    if (!total) {
      return 0;
    }
    return Math.round((timelineStatusCounts.done / total) * 100);
  }, [timelineRows.length, timelineStatusCounts.done]);
  const dashboardRiskPressurePct = useMemo(() => {
    const total = Math.max(0, Number(leadershipMetrics?.total_krs || 0));
    const risk = Math.max(0, Number(leadershipMetrics?.at_risk_count || 0));
    if (!total) {
      return 0;
    }
    return Math.round((risk / total) * 100);
  }, [leadershipMetrics?.at_risk_count, leadershipMetrics?.total_krs]);
  const dashboardFocusMinutes30d = useMemo(() => sumLogMinutes(timelineLogs), [timelineLogs]);
  const dashboardAvgDailyFocus30d = useMemo(
    () => Math.round(dashboardFocusMinutes30d / 30),
    [dashboardFocusMinutes30d],
  );
  const dashboardTopTasks = useMemo(() => groupLogsByTask(timelineLogs).slice(0, 6), [timelineLogs]);
  const dashboardAtRiskRows = useMemo(() => {
    const rows = Array.isArray(leadershipMetrics?.at_risk) ? leadershipMetrics?.at_risk : [];
    return rows.slice(0, 6).map((row) => {
      const payload = asRecord(row) || {};
      return {
        title: String(payload.title || payload.kr_title || "Untitled KR"),
        reason: String(payload.reason || payload.risk_reason || "Needs review"),
        owner: String(payload.owner_username || payload.owner || "Unknown"),
      };
    });
  }, [leadershipMetrics?.at_risk]);

  const dashboardTrendDeltas = useMemo(() => {
    const now = Date.now();
    const recentStart = now - 15 * 24 * 60 * 60 * 1000;
    const historyStart = now - 30 * 24 * 60 * 60 * 1000;
    let recentMinutes = 0;
    let previousMinutes = 0;
    let recentSessions = 0;
    let previousSessions = 0;

    for (const log of timelineLogs) {
      const parsed = parseDateOrNull(log.start_time);
      if (!parsed) {
        continue;
      }
      const ts = parsed.getTime();
      if (ts < historyStart || ts > now) {
        continue;
      }
      const minutes = Math.round(Number(log.duration_minutes || 0));
      if (ts >= recentStart) {
        recentMinutes += minutes;
        recentSessions += 1;
      } else {
        previousMinutes += minutes;
        previousSessions += 1;
      }
    }

    const recentDone = timelineRows.filter(
      (row) => row.status === "DONE" && row.startAt.getTime() >= recentStart,
    ).length;
    const previousDone = timelineRows.filter(
      (row) =>
        row.status === "DONE" &&
        row.startAt.getTime() >= historyStart &&
        row.startAt.getTime() < recentStart,
    ).length;

    const minuteDelta = recentMinutes - previousMinutes;
    const sessionDelta = recentSessions - previousSessions;
    const doneDelta = recentDone - previousDone;
    const minuteDeltaPct = previousMinutes > 0 ? Math.round((minuteDelta / previousMinutes) * 100) : null;

    return {
      recentMinutes,
      previousMinutes,
      recentSessions,
      previousSessions,
      recentDone,
      previousDone,
      minuteDelta,
      sessionDelta,
      doneDelta,
      minuteDeltaPct,
    };
  }, [timelineLogs, timelineRows]);

  const dashboardOwnerLoad = useMemo(() => {
    const rows = new Map<
      string,
      {
        owner: string;
        total: number;
        active: number;
        blocked: number;
        overdue: number;
        completed: number;
      }
    >();
    for (const row of timelineRows) {
      const owner = String(row.assigneeName || "Unassigned");
      const bucket = rows.get(owner) || {
        owner,
        total: 0,
        active: 0,
        blocked: 0,
        overdue: 0,
        completed: 0,
      };
      bucket.total += 1;
      if (row.status === "DONE") {
        bucket.completed += 1;
      } else {
        bucket.active += 1;
      }
      if (row.status === "BLOCKED") {
        bucket.blocked += 1;
      }
      if (row.isOverdue) {
        bucket.overdue += 1;
      }
      rows.set(owner, bucket);
    }
    return [...rows.values()]
      .map((row) => ({
        ...row,
        pressureScore: row.active * 2 + row.blocked * 2 + row.overdue * 3,
      }))
      .sort((left, right) => {
        if (right.pressureScore !== left.pressureScore) {
          return right.pressureScore - left.pressureScore;
        }
        if (right.active !== left.active) {
          return right.active - left.active;
        }
        return right.total - left.total;
      })
      .slice(0, 8);
  }, [timelineRows]);

  const dashboardRiskDrilldown = useMemo(() => {
    const source = Array.isArray(leadershipMetrics?.at_risk) ? leadershipMetrics.at_risk : [];
    return source.slice(0, 8).map((raw, idx) => {
      const payload = asRecord(raw) || {};
      return {
        key: String(payload.id || payload.kr_id || payload.key_result_id || `${idx}`),
        title: String(payload.title || payload.kr_title || "Untitled KR"),
        owner: String(payload.owner_username || payload.owner || "Unknown"),
        reason: String(payload.reason || payload.risk_reason || "Needs review"),
        confidence: parseNumberOrNull(payload.confidence || payload.confidence_score),
        riskScore: parseNumberOrNull(payload.risk_score || payload.score || payload.risk_pct),
        deadline: String(payload.deadline || payload.due_date || payload.end_date || "").trim(),
        lagDays: parseNumberOrNull(payload.days_since_last_checkin || payload.check_in_age_days),
      };
    });
  }, [leadershipMetrics?.at_risk]);

  return {
    dashboardCompletionPct,
    dashboardRiskPressurePct,
    dashboardFocusMinutes30d,
    dashboardAvgDailyFocus30d,
    dashboardTopTasks,
    dashboardAtRiskRows,
    dashboardTrendDeltas,
    dashboardOwnerLoad,
    dashboardRiskDrilldown,
  };
}
