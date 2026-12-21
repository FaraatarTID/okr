"use client";

import type { Dispatch, SetStateAction } from "react";

import type { AuthUser } from "@/lib/api";
import type { AtlasIndexNode } from "@/lib/atlas";
import {
  formatElapsedClock,
  formatOptionalDate,
} from "@/components/atlas-shell/shellDateUtils";

type AtlasTimerModalProps = {
  focusTaskMeta: AtlasIndexNode | null;
  user: AuthUser | null;
  activeTimerStartedAt: string;
  activeTimerElapsedSeconds: number;
  timerSummary: string;
  setTimerSummary: Dispatch<SetStateAction<string>>;
  timerPending: boolean;
  timerError: string;
  timerMessage: string;
  handleTimerStop: () => void | Promise<void>;
  onClose: () => void;
};

export default function AtlasTimerModal({
  focusTaskMeta,
  user,
  activeTimerStartedAt,
  activeTimerElapsedSeconds,
  timerSummary,
  setTimerSummary,
  timerPending,
  timerError,
  timerMessage,
  handleTimerStop,
  onClose,
}: AtlasTimerModalProps) {
  return (
    <div className="timer-modal-overlay" role="dialog" aria-modal="true" aria-label="Focus timer session">
      <div className="timer-modal panel">
        <div className="timer-modal-head">
          <div>
            <p className="kicker" style={{ margin: 0 }}>Focus Timer</p>
            <h3 style={{ margin: "0.12rem 0 0" }}>
              {focusTaskMeta ? focusTaskMeta.title : "Active initiative"}
            </h3>
          </div>
          <button
            className="primary-button"
            type="button"
            onClick={onClose}
          >
            Hide
          </button>
        </div>

        <p style={{ margin: "0.3rem 0 0", color: "var(--ink-soft)", fontSize: "0.82rem" }}>
          Started: {activeTimerStartedAt ? formatOptionalDate(activeTimerStartedAt) : "-"}
        </p>
        <div className="timer-elapsed">{formatElapsedClock(activeTimerElapsedSeconds)}</div>

        <label
          htmlFor="timer-summary-modal"
          style={{ display: "block", marginTop: "0.25rem", fontSize: "0.82rem", color: "var(--ink-soft)" }}
        >
          Session summary
        </label>
        <textarea
          id="timer-summary-modal"
          className="input"
          value={timerSummary}
          onChange={(event) => setTimerSummary(event.target.value)}
          placeholder="Write what was completed, blockers, and next action."
          rows={4}
          style={{ marginTop: "0.2rem" }}
        />

        <div className="timer-modal-actions">
          <button
            className="primary-button"
            type="button"
            onClick={handleTimerStop}
            disabled={timerPending || !user}
          >
            {timerPending ? "Saving..." : "Stop timer + save log"}
          </button>
          <button
            className="primary-button"
            type="button"
            onClick={onClose}
          >
            Close
          </button>
        </div>

        {timerError ? (
          <p style={{ margin: "0.36rem 0 0", color: "var(--error)", fontSize: "0.82rem" }}>{timerError}</p>
        ) : null}
        {timerMessage ? (
          <p style={{ margin: "0.36rem 0 0", color: "var(--accent)", fontSize: "0.82rem" }}>{timerMessage}</p>
        ) : null}
      </div>
    </div>
  );
}
