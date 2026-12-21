import type {
  ExperimentDecisionTypeView,
  RitualCheckInPanelProps,
  RitualExperimentView,
} from "./ritualTypes";

type RitualExperimentLifecycleProps = {
  experiments: RitualExperimentView[];
  panel: RitualCheckInPanelProps;
};

export default function RitualExperimentLifecycle({
  experiments,
  panel,
}: RitualExperimentLifecycleProps) {
  const {
    ritualExperimentCloseDrafts,
    ritualExperimentActionPending,
    updateRitualExperimentCloseDraft,
    ritualExperimentActionError,
    ritualExperimentActionMessage,
    handleRitualExperimentStart,
    handleRitualExperimentClose,
  } = panel;

  return (
    <div
      style={{
        marginTop: "0.35rem",
        border: "1px solid var(--line)",
        borderRadius: 10,
        padding: "0.45rem",
      }}
    >
      <p className="kicker" style={{ margin: 0 }}>
        Experiment Lifecycle
      </p>
      {experiments.length ? (
        <div style={{ marginTop: "0.28rem", display: "grid", gap: "0.35rem" }}>
          {experiments.map((exp) => {
            const expId = Number(exp.id);
            const status = String(exp.status || "PLANNED").toUpperCase();
            const closeDraft = ritualExperimentCloseDrafts[expId] || {
              decision: "ITERATE" as ExperimentDecisionTypeView,
              rationale: "",
            };
            const actionPending = Boolean(ritualExperimentActionPending[expId]);
            return (
              <div
                key={expId}
                style={{
                  border: "1px solid var(--line)",
                  borderRadius: 8,
                  padding: "0.38rem",
                  background: "var(--surface)",
                }}
              >
                <div style={{ display: "flex", gap: "0.35rem", alignItems: "center", flexWrap: "wrap" }}>
                  <strong>#{expId}</strong>
                  <span style={{ fontSize: "0.74rem", color: "var(--ink-soft)" }}>
                    {status}
                  </span>
                </div>
                <div style={{ marginTop: "0.18rem", fontSize: "0.8rem", color: "var(--ink-soft)" }}>
                  {String(exp.hypothesis || "").trim() || "No hypothesis captured."}
                </div>

                {status === "PLANNED" ? (
                  <button
                    className="primary-button"
                    type="button"
                    onClick={() => void handleRitualExperimentStart(expId)}
                    disabled={actionPending}
                    style={{ marginTop: "0.32rem" }}
                  >
                    {actionPending ? "Starting..." : "Start"}
                  </button>
                ) : null}

                {status === "RUNNING" ? (
                  <div style={{ marginTop: "0.32rem", display: "grid", gap: "0.28rem" }}>
                    <select
                      className="input"
                      value={closeDraft.decision}
                      onChange={(event) =>
                        updateRitualExperimentCloseDraft(expId, {
                          decision: event.target.value as ExperimentDecisionTypeView,
                        })
                      }
                    >
                      <option value="ADOPT">Adopt</option>
                      <option value="ITERATE">Iterate</option>
                      <option value="REVERT">Revert</option>
                    </select>
                    <textarea
                      className="input"
                      value={closeDraft.rationale}
                      onChange={(event) =>
                        updateRitualExperimentCloseDraft(expId, {
                          rationale: event.target.value,
                        })
                      }
                      rows={2}
                      placeholder="Decision rationale (required)"
                    />
                    <button
                      className="primary-button"
                      type="button"
                      onClick={() => void handleRitualExperimentClose(expId)}
                      disabled={actionPending}
                    >
                      {actionPending ? "Closing..." : "Close Experiment"}
                    </button>
                  </div>
                ) : null}

                {status === "DECIDED" ? (
                  <p style={{ margin: "0.28rem 0 0", fontSize: "0.78rem", color: "var(--ink-soft)" }}>
                    Decision: {String(exp.decision || "N/A")}
                  </p>
                ) : null}

                {ritualExperimentActionError[expId] ? (
                  <p style={{ margin: "0.28rem 0 0", color: "var(--error)", fontSize: "0.82rem" }}>
                    {ritualExperimentActionError[expId]}
                  </p>
                ) : null}
                {ritualExperimentActionMessage[expId] ? (
                  <p style={{ margin: "0.28rem 0 0", color: "var(--accent)", fontSize: "0.82rem" }}>
                    {ritualExperimentActionMessage[expId]}
                  </p>
                ) : null}
              </div>
            );
          })}
        </div>
      ) : (
        <p style={{ margin: "0.32rem 0 0", color: "var(--ink-soft)", fontSize: "0.82rem" }}>
          No experiments created for this KR yet.
        </p>
      )}
    </div>
  );
}
