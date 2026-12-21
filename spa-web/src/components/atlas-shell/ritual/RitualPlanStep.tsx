import type { Dispatch, SetStateAction } from "react";

import type { WeeklyDraftView, WeeklyPlanDataView } from "./ritualTypes";

type RitualPlanStepProps = {
  startOfWeekIso: () => string;
  endOfWeekIso: () => string;
  weeklyPlanData: WeeklyPlanDataView;
  weeklyDraft: WeeklyDraftView;
  setWeeklyDraft: Dispatch<SetStateAction<WeeklyDraftView>>;
  handleWeeklyPlanSave: (sourceMode?: "weekly" | "ritual") => Promise<void>;
  modeActionPending: boolean;
};

export default function RitualPlanStep({
  startOfWeekIso,
  endOfWeekIso,
  weeklyPlanData,
  weeklyDraft,
  setWeeklyDraft,
  handleWeeklyPlanSave,
  modeActionPending,
}: RitualPlanStepProps) {
  return (
    <div style={{ marginTop: "0.5rem" }}>
      <p style={{ margin: 0, color: "var(--ink-soft)" }}>
        Week: {startOfWeekIso()} to {endOfWeekIso()}
      </p>
      {weeklyPlanData ? (
        <div style={{ marginTop: "0.35rem", border: "1px solid var(--line)", borderRadius: 10, padding: "0.5rem" }}>
          <strong>Current plan</strong>
          <p style={{ margin: "0.24rem 0 0" }}>1. {weeklyPlanData.priority_1 || "-"}</p>
          <p style={{ margin: "0.2rem 0 0" }}>2. {weeklyPlanData.priority_2 || "-"}</p>
          <p style={{ margin: "0.2rem 0 0" }}>3. {weeklyPlanData.priority_3 || "-"}</p>
        </div>
      ) : null}
      <div style={{ marginTop: "0.42rem", display: "grid", gap: "0.35rem" }}>
        <input className="input" value={weeklyDraft.p1} onChange={(event) => setWeeklyDraft((prev) => ({ ...prev, p1: event.target.value }))} placeholder="Priority 1 (required)" />
        <input className="input" value={weeklyDraft.p2} onChange={(event) => setWeeklyDraft((prev) => ({ ...prev, p2: event.target.value }))} placeholder="Priority 2" />
        <input className="input" value={weeklyDraft.p3} onChange={(event) => setWeeklyDraft((prev) => ({ ...prev, p3: event.target.value }))} placeholder="Priority 3" />
        <button
          className="primary-button"
          type="button"
          onClick={() => void handleWeeklyPlanSave("ritual")}
          disabled={modeActionPending}
          style={{ marginTop: "0.1rem" }}
        >
          {modeActionPending ? "Saving..." : "Finish Check-In"}
        </button>
      </div>
    </div>
  );
}
