"use client";

import { useMemo } from "react";

import type { AtlasSnapshotResponse } from "@/lib/atlas";
import type { TimelineTaskRead } from "@/components/atlas-shell/useAtlasModeData";
import {
  addDays,
  endOfDay,
  parseDateOrNull,
  startOfDay,
} from "@/components/atlas-shell/shellDateUtils";
import {
  normalizeTaskStatus,
  timelineStatusLabel,
} from "@/components/atlas-shell/shellUiUtils";
import { clampProgress } from "@/components/atlas-shell/shellAnalyticsUtils";

export type TimelineRow = {
  id: number;
  title: string;
  status: string;
  progress: number;
  assigneeName: string;
  keyResultTitle: string;
  objectiveTitle: string;
  goalTitle: string;
  startAt: Date;
  endAt: Date;
  isProjectedEnd: boolean;
  isOverdue: boolean;
};

export type TimelineStatusCounts = {
  todo: number;
  inProgress: number;
  done: number;
  blocked: number;
  overdue: number;
};

type TimelineStatus = "all" | "todo" | "in_progress" | "done" | "blocked" | "overdue";

type UseTimelineRowsInput = {
  timelineTasks: TimelineTaskRead[];
  snapshotPayload: AtlasSnapshotResponse | null;
  timelineQuery: string;
  timelineStatusFilter: TimelineStatus;
};

export default function useTimelineRows({
  timelineTasks,
  snapshotPayload,
  timelineQuery,
  timelineStatusFilter,
}: UseTimelineRowsInput) {
  const timelineRows = useMemo<TimelineRow[]>(() => {
    if (!timelineTasks.length) {
      return [];
    }
    const usersMap = snapshotPayload?.users_map || {};
    const now = new Date();
    return timelineTasks
      .map((task): TimelineRow | null => {
        const taskId = Number(task.id);
        if (!Number.isFinite(taskId) || taskId <= 0) {
          return null;
        }
        const start = parseDateOrNull(task.start_date) || parseDateOrNull(task.created_at);
        if (!start) {
          return null;
        }
        const deadline = parseDateOrNull(task.deadline);
        const end = deadline || addDays(start, 1);
        const safeEnd = end.getTime() <= start.getTime() ? addDays(start, 1) : end;
        const status = normalizeTaskStatus(task.status);
        const assigneeId = Number(task.assignee_id);
        const assigneeName =
          Number.isFinite(assigneeId) && assigneeId > 0
            ? String(usersMap[String(assigneeId)] || `User #${assigneeId}`)
            : "Unassigned";
        return {
          id: taskId,
          title: String(task.title || `Initiative #${taskId}`),
          status,
          progress: clampProgress(task.effort_ratio ?? task.progress),
          assigneeName,
          keyResultTitle: String(task.key_result?.title || ""),
          objectiveTitle: String(task.key_result?.objective?.title || ""),
          goalTitle: String(task.key_result?.objective?.goal?.title || ""),
          startAt: start,
          endAt: safeEnd,
          isProjectedEnd: !deadline,
          isOverdue: status !== "DONE" && safeEnd.getTime() < now.getTime(),
        };
      })
      .filter((row): row is TimelineRow => Boolean(row))
      .sort((left, right) => left.startAt.getTime() - right.startAt.getTime());
  }, [timelineTasks, snapshotPayload]);

  const timelineWindow = useMemo(() => {
    if (!timelineRows.length) {
      return null;
    }
    let minStart = timelineRows[0].startAt.getTime();
    let maxEnd = timelineRows[0].endAt.getTime();
    for (const row of timelineRows) {
      const startMs = row.startAt.getTime();
      const endMs = row.endAt.getTime();
      if (startMs < minStart) {
        minStart = startMs;
      }
      if (endMs > maxEnd) {
        maxEnd = endMs;
      }
    }
    const start = startOfDay(addDays(new Date(minStart), -1));
    const end = endOfDay(addDays(new Date(maxEnd), 1));
    const spanMs = Math.max(1, end.getTime() - start.getTime());
    const now = Date.now();
    const todayLeftPct = Math.max(0, Math.min(100, ((now - start.getTime()) / spanMs) * 100));
    return { start, end, spanMs, todayLeftPct };
  }, [timelineRows]);

  const timelineStatusCounts = useMemo<TimelineStatusCounts>(() => {
    const totals: TimelineStatusCounts = {
      todo: 0,
      inProgress: 0,
      done: 0,
      blocked: 0,
      overdue: 0,
    };
    for (const row of timelineRows) {
      if (row.status === "DONE") {
        totals.done += 1;
      } else if (row.status === "IN_PROGRESS") {
        totals.inProgress += 1;
      } else if (row.status === "BLOCKED") {
        totals.blocked += 1;
      } else {
        totals.todo += 1;
      }
      if (row.isOverdue) {
        totals.overdue += 1;
      }
    }
    return totals;
  }, [timelineRows]);

  const timelineRowsFiltered = useMemo(() => {
    const query = timelineQuery.trim().toLowerCase();
    return timelineRows.filter((row) => {
      if (timelineStatusFilter === "overdue" && !row.isOverdue) {
        return false;
      }
      if (
        timelineStatusFilter !== "all" &&
        timelineStatusFilter !== "overdue" &&
        row.status.toLowerCase() !== timelineStatusFilter
      ) {
        return false;
      }
      if (!query) {
        return true;
      }
      const composite = [
        row.title,
        row.assigneeName,
        row.keyResultTitle,
        row.objectiveTitle,
        row.goalTitle,
        timelineStatusLabel(row.status),
      ]
        .join(" ")
        .toLowerCase();
      return composite.includes(query);
    });
  }, [timelineQuery, timelineRows, timelineStatusFilter]);

  return {
    timelineRows,
    timelineWindow,
    timelineStatusCounts,
    timelineRowsFiltered,
  };
}
