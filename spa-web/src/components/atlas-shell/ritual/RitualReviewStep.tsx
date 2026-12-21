import type { Dispatch, SetStateAction } from "react";

import type {
  RetroDraftView,
  RitualKrView,
  RitualReviewRangeView,
  RitualExperimentView,
  WorkLogReadView,
} from "./ritualTypes";

type RitualReviewStepProps = {
  ritualKrs: RitualKrView[];
  ritualReviewLogs: WorkLogReadView[];
  toDateShortLabel: (value: Date) => string;
  ritualReviewRange: RitualReviewRangeView;
  retroDraft: RetroDraftView;
  setRetroDraft: Dispatch<SetStateAction<RetroDraftView>>;
  handleRetroCreate: (mode?: "ritual" | "retrobox", weekStartDate?: string) => Promise<void>;
  startOfWeekIso: () => string;
  modeActionPending: boolean;
  ritualReviewExperiments: RitualExperimentView[];
};

export default function RitualReviewStep({
  ritualKrs,
  ritualReviewLogs,
  toDateShortLabel,
  ritualReviewRange,
  retroDraft,
  setRetroDraft,
  handleRetroCreate,
  startOfWeekIso,
  modeActionPending,
  ritualReviewExperiments,
}: RitualReviewStepProps) {
  return (
    <div style={{ marginTop: "0.55rem" }}>
      <p style={{ margin: 0, color: "var(--ink-soft)" }}>
        Review window: {toDateShortLabel(ritualReviewRange.start)} to{" "}
        {toDateShortLabel(ritualReviewRange.end)}
      </p>

      <div style={{ marginTop: "0.5rem", border: "1px solid var(--line)", borderRadius: 10, padding: "0.55rem" }}>
        <p className="kicker" style={{ margin: 0 }}>Effort versus Outcome</p>
        <p style={{ margin: "0.22rem 0 0", fontSize: "0.78rem", color: "var(--ink-soft)" }}>
          Effort is time logged on initiatives. Outcome is measured KR movement
          from check-in values. Effort never enters KR, objective, or goal scores.
        </p>
        <div className="report-list" style={{ marginTop: "0.35rem" }}>
          <article className="report-list-row compact">
            <strong>Effort (initiative time logged)</strong>
            <span>
              {Math.round(
                ritualReviewLogs.reduce(
                  (sum, item) => sum + Number(item.duration_minutes || 0),
                  0,
                ),
              )}{" "}
              minutes in the review window
            </span>
          </article>
          {ritualKrs.slice(0, 6).map((kr) => (
            <article key={kr.id} className="report-list-row compact">
              <strong>{kr.objective?.title || "Key Result"}</strong>
              <span>
                {kr.title || `KR #${kr.id}`}:{" "}
                {Math.round(Number(kr.progress || 0))}% outcome
                {kr.current_value != null
                  ? ` (current ${kr.current_value}${kr.unit ? ` ${kr.unit}` : ""}`
                  : ""}
                {kr.current_value != null
                  ? kr.target_value != null
                    ? ` vs target ${kr.target_value}${kr.unit ? ` ${kr.unit}` : ""})`
                    : ")"
                  : ""}
              </span>
            </article>
          ))}
        </div>
      </div>

      <div style={{ marginTop: "0.5rem", border: "1px solid var(--line)", borderRadius: 10, padding: "0.55rem" }}>
        <p className="kicker" style={{ margin: 0 }}>Retrospective</p>
        <textarea
          className="input"
          value={retroDraft.content}
          onChange={(event) => setRetroDraft((prev) => ({ ...prev, content: event.target.value }))}
          rows={4}
          placeholder="What moved this week? What blocked progress? What will you change next week?"
          style={{ marginTop: "0.35rem" }}
        />
        <input
          className="input"
          value={retroDraft.sentiment}
          onChange={(event) => setRetroDraft((prev) => ({ ...prev, sentiment: event.target.value }))}
          placeholder="Sentiment (optional)"
          style={{ marginTop: "0.35rem" }}
        />
        <button
          className="primary-button"
          type="button"
          onClick={() => void handleRetroCreate("ritual", startOfWeekIso())}
          disabled={modeActionPending}
          style={{ marginTop: "0.42rem" }}
        >
          {modeActionPending ? "Saving..." : "Save Retrospective"}
        </button>
      </div>

      <div style={{ marginTop: "0.5rem", border: "1px solid var(--line)", borderRadius: 10, padding: "0.55rem" }}>
        <p className="kicker" style={{ margin: 0 }}>Experiments Reviewed</p>
        <div className="atlas-node-list" style={{ marginTop: "0.35rem", maxHeight: "28vh" }}>
          {ritualReviewExperiments.length ? (
            ritualReviewExperiments.map((exp) => (
              <div key={exp.id} style={{ padding: "0.38rem 0", borderBottom: "1px solid var(--line)" }}>
                <strong>#{exp.id} • {String(exp.status || "PLANNED")}</strong>
                <div style={{ fontSize: "0.8rem", color: "var(--ink-soft)" }}>
                  KR #{exp.key_result_id}
                </div>
                <div style={{ fontSize: "0.8rem", color: "var(--ink-soft)" }}>
                  {String(exp.hypothesis || "").trim() || "No hypothesis captured."}
                </div>
              </div>
            ))
          ) : (
            <p style={{ margin: 0, color: "var(--ink-soft)" }}>
              No experiments in this review window.
            </p>
          )}
         </div>
      </div>
    </div>
  );
}
