import type { RitualCheckInPanelProps, RitualKrView } from "./ritualTypes";
import RitualExperimentForm from "./RitualExperimentForm";
import RitualExperimentLifecycle from "./RitualExperimentLifecycle";

type RitualCheckInCardProps = {
  kr: RitualKrView;
  panel: RitualCheckInPanelProps;
};

export default function RitualCheckInCard({ kr, panel }: RitualCheckInCardProps) {
  const {
    ritualCheckInDrafts,
    ritualExperimentsByKr,
    ritualExperimentFormOpen,
    setRitualExperimentFormOpen,
    ritualCheckInPending,
    handleRitualCheckInSubmit,
    ritualCheckInError,
    ritualCheckInMessage,
    updateRitualCheckInDraft,
    formatOptionalNumber,
  } = panel;

  const draft = ritualCheckInDrafts[kr.id];
  const experiments = ritualExperimentsByKr[kr.id] || [];
  const runningExperiments = experiments.filter(
    (exp) => String(exp.status || "").toUpperCase() === "RUNNING",
  );
  const variationType = draft?.variationType || "COMMON_CAUSE";
  const isSaved = Boolean(ritualCheckInMessage[kr.id]);

  return (
    <div
      className={`checkin-kr-card${isSaved ? " is-saved" : ""}`}
      style={{}}
    >
      <div className="checkin-kr-heading">
        <div>
          <span className="checkin-kr-number">KR {kr.id}</span>
          <strong>{kr.title || `KR #${kr.id}`}</strong>
        </div>
        {isSaved ? <span className="checkin-saved">Saved</span> : null}
      </div>
      <div className="checkin-kr-context">
        Progress {Math.round(Number(kr.progress || 0))}% • {kr.objective?.title || "No objective"}
      </div>
      <div className="checkin-metric-strip">
        <span>Current: {formatOptionalNumber(kr.current_value)}</span>
        <span>Start: {formatOptionalNumber(kr.start_value)}</span>
        <span>Target: {formatOptionalNumber(kr.target_value)}</span>
        {kr.start_value != null && kr.target_value != null && Number(kr.target_value) !== Number(kr.start_value) && (
          <span style={{ color: Number(kr.target_value) > Number(kr.start_value) ? "var(--accent)" : "var(--error)" }}>
            {Number(kr.target_value) > Number(kr.start_value) ? "↑ Higher better" : "↓ Lower better"}
          </span>
        )}
        {kr.unit ? <span>({kr.unit})</span> : null}
      </div>

      <div className="checkin-primary-fields">
        <div>
          <label style={{ display: "block", fontSize: "0.72rem", color: "var(--ink-soft)", marginBottom: "0.15rem" }}>
            Metric Value
          </label>
          <input
            className="input"
            value={draft?.value || ""}
            onChange={(event) => updateRitualCheckInDraft(kr.id, { value: event.target.value })}
            placeholder={kr.target_value != null ? `e.g. ${formatOptionalNumber(kr.target_value)}` : "Enter numeric value"}
          />
        </div>
        <div>
          <label style={{ display: "block", fontSize: "0.72rem", color: "var(--ink-soft)", marginBottom: "0.15rem" }}>
            Confidence
          </label>
          <select
            className="input"
            value={draft?.confidence || "CONFIDENT"}
            onChange={(event) => updateRitualCheckInDraft(kr.id, { confidence: event.target.value as "CONFIDENT" | "UNCERTAIN" })}
          >
            <option value="CONFIDENT">Confident</option>
            <option value="UNCERTAIN">Uncertain</option>
          </select>
        </div>
      </div>

      <textarea
        className="input"
        value={draft?.comment || ""}
        onChange={(event) => updateRitualCheckInDraft(kr.id, { comment: event.target.value })}
        placeholder="Check-in comment (required when uncertain)"
        rows={2}
        style={{ marginTop: "0.35rem" }}
      />

      <label className="checkin-field-label" htmlFor={`variation-${kr.id}`}>Variation signal</label>
      <select
        id={`variation-${kr.id}`}
        className="input"
        value={variationType}
        onChange={(event) =>
          updateRitualCheckInDraft(kr.id, {
            variationType: event.target.value as "COMMON_CAUSE" | "SPECIAL_CAUSE",
          })
        }
        style={{ marginTop: "0.35rem" }}
      >
        <option value="COMMON_CAUSE">Common cause</option>
        <option value="SPECIAL_CAUSE">Special cause</option>
      </select>

      {variationType === "SPECIAL_CAUSE" ? (
        <input
          className="input"
          value={draft?.specialCauseNote || ""}
          onChange={(event) =>
            updateRitualCheckInDraft(kr.id, { specialCauseNote: event.target.value })
          }
          placeholder="Special-cause note (required)"
          style={{ marginTop: "0.35rem" }}
        />
      ) : (
        <div style={{ marginTop: "0.35rem" }}>
          <select
            className="input"
            value={draft?.experimentId || ""}
            onChange={(event) =>
              updateRitualCheckInDraft(kr.id, { experimentId: event.target.value })
            }
          >
            <option value="">No linked experiment</option>
            {runningExperiments.map((exp) => (
              <option key={exp.id} value={exp.id}>
                #{exp.id} • RUNNING •{" "}
                {String(exp.hypothesis || "").slice(0, 72)}
              </option>
            ))}
          </select>
          <div style={{ display: "flex", gap: "0.35rem", marginTop: "0.35rem", flexWrap: "wrap" }}>
            <button
              className="primary-button"
              type="button"
              onClick={() =>
                setRitualExperimentFormOpen((prev) => ({
                  ...prev,
                  [kr.id]: !prev[kr.id],
                }))
              }
            >
              {ritualExperimentFormOpen[kr.id] ? "Hide Experiment Form" : "Create Experiment"}
            </button>
          </div>
          {ritualExperimentFormOpen[kr.id] ? (
            <RitualExperimentForm kr={kr} panel={panel} />
          ) : null}
          <RitualExperimentLifecycle experiments={experiments} panel={panel} />
        </div>
      )}

        <button
          className="primary-button"
          type="button"
          style={{ marginTop: "0.4rem" }}
          onClick={() => void handleRitualCheckInSubmit(kr)}
          disabled={Boolean(ritualCheckInPending[kr.id])}
        >
          {ritualCheckInPending[kr.id] ? "Saving..." : "Submit Check-In"}
        </button>
        {ritualCheckInError[kr.id] ? (
          <p style={{ margin: "0.28rem 0 0", color: "var(--error)", fontSize: "0.82rem" }}>
            {ritualCheckInError[kr.id]}
          </p>
        ) : null}
        {ritualCheckInMessage[kr.id] ? (
          <p style={{ margin: "0.28rem 0 0", color: "var(--accent)", fontSize: "0.82rem" }}>
            {ritualCheckInMessage[kr.id]}
          </p>
        ) : null}
    </div>
  );
}
