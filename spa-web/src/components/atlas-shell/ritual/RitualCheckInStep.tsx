import RitualCheckInCard from "./RitualCheckInCard";
import type { RitualCheckInPanelProps } from "./ritualTypes";

type RitualCheckInStepProps = RitualCheckInPanelProps;

export default function RitualCheckInStep(props: RitualCheckInStepProps) {
  const { ritualKrs, setRitualStep } = props;

  return (
    <>
      <div className="checkin-guide">
        <p className="kicker" style={{ margin: 0 }}>Check-In Guide</p>
        <p style={{ margin: "0.2rem 0 0", fontSize: "0.78rem", color: "var(--ink-soft)" }}>
          For each KR: enter the current metric value and classify the change.
          <br />
          <strong>Common Cause</strong> = normal system behavior. Optionally link to a running experiment.
          <br />
          <strong>Special Cause</strong> = exceptional event. Add a note explaining what happened.
          <br />
          If the AI projection differs from your actual progress, you planned too much or too little work — write this insight in your retro (Step 1).
        </p>
      </div>

      <div className="checkin-queue">
        {ritualKrs.length ? (
          ritualKrs.map((kr) => <RitualCheckInCard key={kr.id} kr={kr} panel={props} />)
        ) : (
          <p style={{ margin: 0, color: "var(--ink-soft)" }}>All clear for this cycle.</p>
        )}
      </div>
      <div style={{ display: "flex", justifyContent: "flex-end", marginTop: "0.45rem" }}>
        <button className="primary-button" type="button" onClick={() => setRitualStep(3)}>
          Next: Plan
        </button>
      </div>
    </>
  );
}
