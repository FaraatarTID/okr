"use client";

import { useMemo } from "react";

import type {
  KeyResultRead,
  WeeklyPlanRead,
  WorkLogRead,
} from "@/components/atlas-shell/useAtlasModeData";
import {
  formatOptionalDate,
  parseDateOrNull,
} from "@/components/atlas-shell/shellDateUtils";
import {
  averageLogMinutes,
  groupLogsByTask,
  sumLogMinutes,
} from "@/components/atlas-shell/shellAnalyticsUtils";

type UseModeMetricsInput = {
  dailyLogQuery: string;
  dailyLogs: WorkLogRead[];
  weeklyLogs: WorkLogRead[];
  weeklyPlanData: WeeklyPlanRead | null;
  ritualKrs: KeyResultRead[];
  ritualCheckInMessage: Record<number, string>;
};

export default function useModeMetrics({
  dailyLogQuery,
  dailyLogs,
  weeklyLogs,
  weeklyPlanData,
  ritualKrs,
  ritualCheckInMessage,
}: UseModeMetricsInput) {
  const ritualSubmittedCount = useMemo(() => {
    if (!ritualKrs.length) {
      return 0;
    }
    return ritualKrs.reduce((count, kr) => {
      return ritualCheckInMessage[kr.id] ? count + 1 : count;
    }, 0);
  }, [ritualCheckInMessage, ritualKrs]);

  const dailyLogsFiltered = useMemo(() => {
    const query = dailyLogQuery.trim().toLowerCase();
    if (!query) {
      return dailyLogs;
    }
    return dailyLogs.filter((row) => {
      const text = [
        row.task?.title || "",
        row.summary || "",
        formatOptionalDate(row.start_time),
      ]
        .join(" ")
        .toLowerCase();
      return text.includes(query);
    });
  }, [dailyLogQuery, dailyLogs]);

  const dailyTotalMinutes = useMemo(() => sumLogMinutes(dailyLogsFiltered), [dailyLogsFiltered]);
  const dailyAverageMinutes = useMemo(
    () => averageLogMinutes(dailyLogsFiltered),
    [dailyLogsFiltered],
  );
  const dailyDeepWorkShare = useMemo(() => {
    if (!dailyLogsFiltered.length) {
      return 0;
    }
    const deepWorkSessions = dailyLogsFiltered.filter(
      (row) => Number(row.duration_minutes || 0) >= 45,
    ).length;
    return Math.round((deepWorkSessions / dailyLogsFiltered.length) * 100);
  }, [dailyLogsFiltered]);
  const dailyTopTasks = useMemo(() => groupLogsByTask(dailyLogsFiltered).slice(0, 5), [dailyLogsFiltered]);
  const dailyTimeBands = useMemo(() => {
    const bands = {
      morning: 0,
      afternoon: 0,
      evening: 0,
    };
    for (const row of dailyLogsFiltered) {
      const parsed = parseDateOrNull(row.start_time);
      const hour = parsed ? parsed.getHours() : null;
      const minutes = Math.round(Number(row.duration_minutes || 0));
      if (hour === null) {
        continue;
      }
      if (hour < 12) {
        bands.morning += minutes;
      } else if (hour < 18) {
        bands.afternoon += minutes;
      } else {
        bands.evening += minutes;
      }
    }
    return bands;
  }, [dailyLogsFiltered]);

  const weeklyTotalMinutes = useMemo(() => sumLogMinutes(weeklyLogs), [weeklyLogs]);
  const weeklyAverageMinutes = useMemo(() => averageLogMinutes(weeklyLogs), [weeklyLogs]);
  const weeklyTopTasks = useMemo(() => groupLogsByTask(weeklyLogs).slice(0, 6), [weeklyLogs]);
  const weeklyPriorityCoverage = useMemo(() => {
    const priorities = [weeklyPlanData?.priority_1, weeklyPlanData?.priority_2, weeklyPlanData?.priority_3];
    const filled = priorities.filter((item) => String(item || "").trim()).length;
    return { filled, total: 3, pct: Math.round((filled / 3) * 100) };
  }, [weeklyPlanData]);

  return {
    ritualSubmittedCount,
    dailyLogsFiltered,
    dailyTotalMinutes,
    dailyAverageMinutes,
    dailyDeepWorkShare,
    dailyTopTasks,
    dailyTimeBands,
    weeklyTotalMinutes,
    weeklyAverageMinutes,
    weeklyTopTasks,
    weeklyPriorityCoverage,
  };
}
