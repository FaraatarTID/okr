"use client";

import RitualCheckInStep from "@/components/atlas-shell/ritual/RitualCheckInStep";
import RitualPlanStep from "@/components/atlas-shell/ritual/RitualPlanStep";
import RitualReviewStep from "@/components/atlas-shell/ritual/RitualReviewStep";
import type { RitualModePanelProps } from "@/components/atlas-shell/ritual/ritualTypes";

export default function RitualModePanel({
  ritualStep,
  setRitualStep,
  cycleLabel,
  ritualKrs,
  ritualSubmittedCount,
  ritualReviewLogs,
  ritualReviewExperiments,
  toDateShortLabel,
  ritualReviewRange,
  retroDraft,
  setRetroDraft,
  handleRetroCreate,
  startOfWeekIso,
  modeActionPending,
  ritualCheckInDrafts,
  ritualExperimentsByKr,
  ritualExperimentDrafts,
  ritualExperimentFormOpen,
  setRitualExperimentFormOpen,
  ritualExperimentPending,
  ritualExperimentError,
  ritualExperimentMessage,
  ritualExperimentCloseDrafts,
  ritualExperimentActionPending,
  updateRitualExperimentCloseDraft,
  ritualExperimentActionError,
  ritualExperimentActionMessage,
  updateRitualCheckInDraft,
  updateRitualExperimentDraft,
  handleRitualExperimentCreate,
  handleRitualExperimentStart,
  handleRitualExperimentClose,
  formatOptionalNumber,
  ritualCheckInPending,
  handleRitualCheckInSubmit,
  ritualCheckInError,
  ritualCheckInMessage,
  weeklyPlanData,
  weeklyDraft,
  setWeeklyDraft,
  handleWeeklyPlanSave,
  endOfWeekIso,
}: RitualModePanelProps) {
  return (
    <div className="checkin-workspace">
      <div className="checkin-header">
        <div>
          <p className="kicker">Weekly ritual</p>
          <h2>Check-In</h2>
          <p>Capture measurable movement, explain the signal, and choose the next focused action.</p>
        </div>
        <div className="checkin-cycle-badge">{cycleLabel}</div>
      </div>

      <div className="checkin-stepper" role="tablist" aria-label="Check-In steps">
        <button
          type="button"
          className="primary-button"
          aria-current={ritualStep === 1 ? "step" : undefined}
          onClick={() => setRitualStep(1)}
        >
          1. Review
        </button>
        <button
          type="button"
          className="primary-button"
          aria-current={ritualStep === 2 ? "step" : undefined}
          onClick={() => setRitualStep(2)}
        >
          2. Check-Ins
        </button>
        <button
          type="button"
          className="primary-button"
          aria-current={ritualStep === 3 ? "step" : undefined}
          onClick={() => setRitualStep(3)}
        >
          3. Plan
        </button>
      </div>

      <div className="checkin-summary" aria-label="Check-In progress">
        <span>KRs needing check-in: {ritualKrs.length}</span>
        <span>
          Submitted: {ritualSubmittedCount}/{ritualKrs.length}
        </span>
        <span>Remaining: {Math.max(0, ritualKrs.length - ritualSubmittedCount)}</span>
        <span>
          Effort logged:{" "}
          {Math.round(
            ritualReviewLogs.reduce((sum, item) => sum + Number(item.duration_minutes || 0), 0),
          )}{" "}
          minutes
        </span>
        <span>Experiments reviewed: {ritualReviewExperiments.length}</span>
      </div>

      {ritualStep === 1 ? (
        <RitualReviewStep
          ritualKrs={ritualKrs}
          ritualReviewLogs={ritualReviewLogs}
          toDateShortLabel={toDateShortLabel}
          ritualReviewRange={ritualReviewRange}
          retroDraft={retroDraft}
          setRetroDraft={setRetroDraft}
          handleRetroCreate={handleRetroCreate}
          startOfWeekIso={startOfWeekIso}
          modeActionPending={modeActionPending}
          ritualReviewExperiments={ritualReviewExperiments}
        />
      ) : null}

      {ritualStep === 2 ? (
        <RitualCheckInStep
          ritualKrs={ritualKrs}
          ritualCheckInDrafts={ritualCheckInDrafts}
          ritualExperimentsByKr={ritualExperimentsByKr}
          ritualExperimentDrafts={ritualExperimentDrafts}
          ritualExperimentFormOpen={ritualExperimentFormOpen}
          setRitualExperimentFormOpen={setRitualExperimentFormOpen}
          ritualExperimentPending={ritualExperimentPending}
          ritualExperimentError={ritualExperimentError}
          ritualExperimentMessage={ritualExperimentMessage}
          ritualExperimentCloseDrafts={ritualExperimentCloseDrafts}
          ritualExperimentActionPending={ritualExperimentActionPending}
          updateRitualExperimentCloseDraft={updateRitualExperimentCloseDraft}
          ritualExperimentActionError={ritualExperimentActionError}
          ritualExperimentActionMessage={ritualExperimentActionMessage}
          updateRitualCheckInDraft={updateRitualCheckInDraft}
          updateRitualExperimentDraft={updateRitualExperimentDraft}
          handleRitualExperimentCreate={handleRitualExperimentCreate}
          handleRitualExperimentStart={handleRitualExperimentStart}
          handleRitualExperimentClose={handleRitualExperimentClose}
          formatOptionalNumber={formatOptionalNumber}
          ritualCheckInPending={ritualCheckInPending}
          handleRitualCheckInSubmit={handleRitualCheckInSubmit}
          ritualCheckInError={ritualCheckInError}
          ritualCheckInMessage={ritualCheckInMessage}
          setRitualStep={setRitualStep}
        />
      ) : null}

      {ritualStep === 3 ? (
        <RitualPlanStep
          startOfWeekIso={startOfWeekIso}
          endOfWeekIso={endOfWeekIso}
          weeklyPlanData={weeklyPlanData}
          weeklyDraft={weeklyDraft}
          setWeeklyDraft={setWeeklyDraft}
          handleWeeklyPlanSave={handleWeeklyPlanSave}
          modeActionPending={modeActionPending}
        />
      ) : null}

      <div style={{ display: "flex", justifyContent: "space-between", marginTop: "0.6rem", gap: "0.5rem" }}>
        <button
          className="primary-button"
          type="button"
          onClick={() => setRitualStep((prev) => (prev > 1 ? ((prev - 1) as 1 | 2 | 3) : prev))}
          disabled={ritualStep === 1}
        >
          Back
        </button>
        <button
          className="primary-button"
          type="button"
          onClick={() => setRitualStep((prev) => (prev < 3 ? ((prev + 1) as 1 | 2 | 3) : prev))}
          disabled={ritualStep === 3}
        >
          Next
        </button>
      </div>
    </div>
  );
}
