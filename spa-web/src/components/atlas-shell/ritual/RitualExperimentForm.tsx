import type { RitualCheckInPanelProps, RitualKrView } from "./ritualTypes";

type RitualExperimentFormProps = {
  kr: RitualKrView;
  panel: RitualCheckInPanelProps;
};

export default function RitualExperimentForm({ kr, panel }: RitualExperimentFormProps) {
  const {
    ritualExperimentDrafts,
    updateRitualExperimentDraft,
    handleRitualExperimentCreate,
    ritualExperimentPending,
    ritualExperimentError,
    ritualExperimentMessage,
  } = panel;
  const experimentDraft = ritualExperimentDrafts[kr.id] || {
    hypothesis: "",
    changeDescription: "",
    expectedEffectDirection: "",
    expectedEffectSize: "",
  };

  return (
    <div style={{ marginTop: "0.35rem", border: "1px solid var(--line)", borderRadius: 10, padding: "0.45rem" }}>
      <input
        className="input"
        value={experimentDraft.hypothesis}
        onChange={(event) =>
          updateRitualExperimentDraft(kr.id, { hypothesis: event.target.value })
        }
        placeholder="Hypothesis"
      />
      <input
        className="input"
        value={experimentDraft.changeDescription}
        onChange={(event) =>
          updateRitualExperimentDraft(kr.id, { changeDescription: event.target.value })
        }
        placeholder="Change description"
        style={{ marginTop: "0.35rem" }}
      />
      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "0.35rem", marginTop: "0.35rem" }}>
        <select
          className="input"
          value={experimentDraft.expectedEffectDirection}
          onChange={(event) =>
            updateRitualExperimentDraft(kr.id, {
              expectedEffectDirection: event.target.value as "" | "UP" | "DOWN",
            })
          }
        >
          <option value="">Effect direction (optional)</option>
          <option value="UP">Up</option>
          <option value="DOWN">Down</option>
        </select>
        <input
          className="input"
          value={experimentDraft.expectedEffectSize}
          onChange={(event) =>
            updateRitualExperimentDraft(kr.id, { expectedEffectSize: event.target.value })
          }
          placeholder="Effect size (optional)"
        />
      </div>
      <button
        className="primary-button"
        type="button"
        onClick={() => void handleRitualExperimentCreate(kr)}
        disabled={Boolean(ritualExperimentPending[kr.id])}
        style={{ marginTop: "0.4rem" }}
      >
        {ritualExperimentPending[kr.id] ? "Creating..." : "Create Experiment"}
      </button>
      {ritualExperimentError[kr.id] ? (
        <p style={{ margin: "0.28rem 0 0", color: "var(--error)", fontSize: "0.82rem" }}>
          {ritualExperimentError[kr.id]}
        </p>
      ) : null}
      {ritualExperimentMessage[kr.id] ? (
        <p style={{ margin: "0.28rem 0 0", color: "var(--accent)", fontSize: "0.82rem" }}>
          {ritualExperimentMessage[kr.id]}
        </p>
      ) : null}
    </div>
  );
}
