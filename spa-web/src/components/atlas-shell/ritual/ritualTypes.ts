import type { Dispatch, SetStateAction } from "react";

export type WorkLogReadView = {
  duration_minutes?: number | null;
};

export type RitualReviewRangeView = {
  start: Date;
  end: Date;
};

export type RetroDraftView = {
  content: string;
  sentiment: string;
};

export type WeeklyPlanDataView = {
  priority_1?: string | null;
  priority_2?: string | null;
  priority_3?: string | null;
} | null;

export type WeeklyDraftView = {
  p1: string;
  p2: string;
  p3: string;
};

export type ExperimentDecisionTypeView = "ADOPT" | "ITERATE" | "REVERT" | "UNKNOWN";

export type RitualExperimentView = {
  id: number;
  key_result_id: number;
  hypothesis?: string | null;
  status?: "PLANNED" | "RUNNING" | "DECIDED" | null;
  decision?: ExperimentDecisionTypeView | null;
};

export type RitualKrView = {
  id: number;
  title?: string | null;
  progress?: number | null;
  current_value?: number | null;
  start_value?: number | null;
  target_value?: number | null;
  metric_type?: string | null;
  unit?: string | null;
  objective?: { title?: string | null } | null;
};

export type CheckInDraftView = {
  value: string;
  confidence: "CONFIDENT" | "UNCERTAIN";
  comment: string;
  variationType: "COMMON_CAUSE" | "SPECIAL_CAUSE";
  specialCauseNote: string;
  experimentId: string;
};

export type ExperimentDraftView = {
  hypothesis: string;
  changeDescription: string;
  expectedEffectDirection: "" | "UP" | "DOWN";
  expectedEffectSize: string;
};

export type ExperimentCloseDraftView = {
  decision: ExperimentDecisionTypeView;
  rationale: string;
};

export type RitualModePanelProps = {
  ritualStep: 1 | 2 | 3;
  setRitualStep: Dispatch<SetStateAction<1 | 2 | 3>>;
  cycleLabel: string;
  ritualKrs: RitualKrView[];
  ritualSubmittedCount: number;
  ritualReviewLogs: WorkLogReadView[];
  ritualReviewExperiments: RitualExperimentView[];
  toDateShortLabel: (value: Date) => string;
  ritualReviewRange: RitualReviewRangeView;
  retroDraft: RetroDraftView;
  setRetroDraft: Dispatch<SetStateAction<RetroDraftView>>;
  handleRetroCreate: (mode?: "ritual" | "retrobox", weekStartDate?: string) => Promise<void>;
  startOfWeekIso: () => string;
  modeActionPending: boolean;
  ritualCheckInDrafts: Record<number, CheckInDraftView>;
  ritualExperimentsByKr: Record<number, RitualExperimentView[]>;
  ritualExperimentDrafts: Record<number, ExperimentDraftView>;
  ritualExperimentFormOpen: Record<number, boolean>;
  setRitualExperimentFormOpen: Dispatch<SetStateAction<Record<number, boolean>>>;
  ritualExperimentPending: Record<number, boolean>;
  ritualExperimentError: Record<number, string>;
  ritualExperimentMessage: Record<number, string>;
  ritualExperimentCloseDrafts: Record<number, ExperimentCloseDraftView>;
  ritualExperimentActionPending: Record<number, boolean>;
  updateRitualExperimentCloseDraft: (
    experimentId: number,
    patch: Partial<ExperimentCloseDraftView>,
  ) => void;
  ritualExperimentActionError: Record<number, string>;
  ritualExperimentActionMessage: Record<number, string>;
  updateRitualCheckInDraft: (krId: number, patch: Partial<CheckInDraftView>) => void;
  updateRitualExperimentDraft: (krId: number, patch: Partial<ExperimentDraftView>) => void;
  handleRitualExperimentCreate: (kr: RitualKrView) => Promise<void>;
  handleRitualExperimentStart: (experimentId: number) => Promise<void>;
  handleRitualExperimentClose: (experimentId: number) => Promise<void>;
  formatOptionalNumber: (value: unknown) => string;
  ritualCheckInPending: Record<number, boolean>;
  handleRitualCheckInSubmit: (kr: RitualKrView) => Promise<void>;
  ritualCheckInError: Record<number, string>;
  ritualCheckInMessage: Record<number, string>;
  weeklyPlanData: WeeklyPlanDataView;
  weeklyDraft: WeeklyDraftView;
  setWeeklyDraft: Dispatch<SetStateAction<WeeklyDraftView>>;
  handleWeeklyPlanSave: (sourceMode?: "weekly" | "ritual") => Promise<void>;
  endOfWeekIso: () => string;
};

export type RitualCheckInPanelProps = Pick<
  RitualModePanelProps,
  | "ritualKrs"
  | "ritualCheckInDrafts"
  | "ritualExperimentsByKr"
  | "ritualExperimentDrafts"
  | "ritualExperimentFormOpen"
  | "setRitualExperimentFormOpen"
  | "ritualExperimentPending"
  | "ritualExperimentError"
  | "ritualExperimentMessage"
  | "ritualExperimentCloseDrafts"
  | "ritualExperimentActionPending"
  | "updateRitualExperimentCloseDraft"
  | "ritualExperimentActionError"
  | "ritualExperimentActionMessage"
  | "updateRitualCheckInDraft"
  | "updateRitualExperimentDraft"
  | "handleRitualExperimentCreate"
  | "handleRitualExperimentStart"
  | "handleRitualExperimentClose"
  | "formatOptionalNumber"
  | "ritualCheckInPending"
  | "handleRitualCheckInSubmit"
  | "ritualCheckInError"
  | "ritualCheckInMessage"
  | "setRitualStep"
>;
