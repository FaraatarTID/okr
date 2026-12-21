"use client";

import dynamic from "next/dynamic";
import {
  type ComponentProps,
  type ReactNode,
  useCallback,
  useMemo,
  useState,
} from "react";
import { useRouter } from "next/navigation";

import type { AtlasIndexNode } from "@/lib/atlas";
import { type CycleSummary } from "@/lib/api";
import useCyclesSource from "@/components/atlas-shell/useCyclesSource";
import {
  DEFAULT_LENS,
  DEFAULT_MODE,
  buildDeepLinkQuery,
} from "@/lib/deeplink";
import { modeDisplayLabel } from "@/components/atlas-shell/navigation";
import type AdminModePanelComponent from "@/components/atlas-shell/AdminModePanel";
import type { AdminTab } from "@/components/atlas-shell/AdminModePanel";
import DashboardModePanel from "@/components/atlas-shell/DashboardModePanel";
import ShellSidebar from "@/components/atlas-shell/ShellSidebar";
import type TimelineModePanelComponent from "@/components/atlas-shell/TimelineModePanel";
import type WeeklyModePanelComponent from "@/components/atlas-shell/WeeklyModePanel";
import type DailyModePanelComponent from "@/components/atlas-shell/DailyModePanel";
import type RitualModePanelComponent from "@/components/atlas-shell/RitualModePanel";
import type RetroboxModePanelComponent from "@/components/atlas-shell/RetroboxModePanel";
import type AtlasFocusMapPanelComponent from "@/components/atlas-shell/AtlasFocusMapPanel";
import type AtlasModeControlsPanelComponent from "@/components/atlas-shell/AtlasModeControlsPanel";
import type InspectorAiAssistPanelComponent from "@/components/atlas-shell/InspectorAiAssistPanel";
import AtlasInspectorModal from "@/components/atlas-shell/AtlasInspectorModal";
import AtlasCreateNodeModal from "@/components/atlas-shell/AtlasCreateNodeModal";
import AtlasTimerModal from "@/components/atlas-shell/AtlasTimerModal";
import useInspectorAuxData from "@/components/atlas-shell/useInspectorAuxData";
import useLeadershipInsights from "@/components/atlas-shell/useLeadershipInsights";
import useAtlasModeData from "@/components/atlas-shell/useAtlasModeData";
import useReportGeneration from "@/components/atlas-shell/useReportGeneration";
import useTimerSession from "@/components/atlas-shell/useTimerSession";
import useAiProgressAssist from "@/components/atlas-shell/useAiProgressAssist";
import useInspectorNodeActions from "@/components/atlas-shell/useInspectorNodeActions";
import useRitualActions from "@/components/atlas-shell/useRitualActions";
import useAdminActions from "@/components/atlas-shell/useAdminActions";
import useAdminResources from "@/components/atlas-shell/useAdminResources";
import useModeActions from "@/components/atlas-shell/useModeActions";
import useMindmapData from "@/components/atlas-shell/useMindmapData";
import useAuthBootstrap from "@/components/atlas-shell/useAuthBootstrap";
import useSnapshotLifecycle from "@/components/atlas-shell/useSnapshotLifecycle";
import useDeepLinkCycleBootstrap from "@/components/atlas-shell/useDeepLinkCycleBootstrap";
import useAtlasNavigation from "@/components/atlas-shell/useAtlasNavigation";
import useSelectionFocusSync from "@/components/atlas-shell/useSelectionFocusSync";
import useShellAccessControl from "@/components/atlas-shell/useShellAccessControl";
import useModeStateReset from "@/components/atlas-shell/useModeStateReset";
import useAtlasViewData from "@/components/atlas-shell/useAtlasViewData";
import useTimelineRows from "@/components/atlas-shell/useTimelineRows";
import useModeMetrics from "@/components/atlas-shell/useModeMetrics";
import useDashboardMetrics from "@/components/atlas-shell/useDashboardMetrics";
import useShellOptions from "@/components/atlas-shell/useShellOptions";
import useShellModals from "@/components/atlas-shell/useShellModals";
import {
  endOfWeekIso,
  formatOptionalDate,
  formatOptionalNumber,
  reviewWindow,
  startOfWeekIso,
  toDateInputValue,
  toDateShortLabel,
  toIsoEnd,
  toIsoStart,
} from "@/components/atlas-shell/shellDateUtils";
import {
  cycleDisplayLabel,
  parseOwnerIds,
  cyclePeriodLabel,
  timelineStatusLabel,
} from "@/components/atlas-shell/shellUiUtils";

type ResolvedCycle = Pick<
  CycleSummary,
  "id" | "title" | "start_date" | "end_date"
> & { is_active?: boolean };

const TYPE_TAG: Record<AtlasIndexNode["type"], string> = {
  GOAL: "G",
  OBJECTIVE: "O",
  KEY_RESULT: "KR",
  INITIATIVE: "I",
  // Deprecated compatibility tag.
  TASK: "T",
};

function PanelLoading() {
  return (
    <div role="status" className="panel" style={{ padding: "0.8rem", marginTop: "0.6rem" }}>
      Loading workspace panel…
    </div>
  );
}

const AdminModePanel = dynamic<ComponentProps<typeof AdminModePanelComponent>>(
  () => import("@/components/atlas-shell/AdminModePanel"),
  { loading: PanelLoading },
);
const TimelineModePanel = dynamic<ComponentProps<typeof TimelineModePanelComponent>>(
  () => import("@/components/atlas-shell/TimelineModePanel"),
  { loading: PanelLoading },
);
const WeeklyModePanel = dynamic<ComponentProps<typeof WeeklyModePanelComponent>>(
  () => import("@/components/atlas-shell/WeeklyModePanel"),
  { loading: PanelLoading },
);
const DailyModePanel = dynamic<ComponentProps<typeof DailyModePanelComponent>>(
  () => import("@/components/atlas-shell/DailyModePanel"),
  { loading: PanelLoading },
);
const RitualModePanel = dynamic<ComponentProps<typeof RitualModePanelComponent>>(
  () => import("@/components/atlas-shell/RitualModePanel"),
  { loading: PanelLoading },
);
const RetroboxModePanel = dynamic<ComponentProps<typeof RetroboxModePanelComponent>>(
  () => import("@/components/atlas-shell/RetroboxModePanel"),
  { loading: PanelLoading },
);
const AtlasFocusMapPanel = dynamic<ComponentProps<typeof AtlasFocusMapPanelComponent>>(
  () => import("@/components/atlas-shell/AtlasFocusMapPanel"),
  { loading: PanelLoading },
);
const AtlasModeControlsPanel = dynamic<ComponentProps<typeof AtlasModeControlsPanelComponent>>(
  () => import("@/components/atlas-shell/AtlasModeControlsPanel"),
  { loading: PanelLoading },
);
const InspectorAiAssistPanel = dynamic<ComponentProps<typeof InspectorAiAssistPanelComponent>>(
  () => import("@/components/atlas-shell/InspectorAiAssistPanel"),
  { loading: PanelLoading },
);

export function ShellAccessGate({
  accessReady,
  pendingMessage = "Checking workspace access...",
  children,
}: {
  accessReady: boolean;
  pendingMessage?: string;
  children?: ReactNode;
}) {
  if (!accessReady) {
    return (
      <main className="page-shell">
        <section className="panel" role="status" aria-live="polite" style={{ padding: "1rem" }}>
          <p className="kicker">Atlas SPA</p>
          <p style={{ margin: "0.2rem 0 0", color: "var(--ink-soft)" }}>{pendingMessage}</p>
        </section>
      </main>
    );
  }
  return <>{children}</>;
}

export default function AtlasShell() {
  const router = useRouter();
  const routerReplace = useCallback((href: string) => router.replace(href), [router]);
  const [cycleId, setCycleId] = useState("");
  const [resolvedCycle, setResolvedCycle] = useState<ResolvedCycle | null>(null);
  const [cycleResolveError, setCycleResolveError] = useState("");
  const [sessionCycles, setSessionCycles] = useState<CycleSummary[]>([]);
  const [adminTab, setAdminTab] = useState<AdminTab>("cycles");
  const [mode, setMode] = useState(DEFAULT_MODE);
  const [dailyLogQuery, setDailyLogQuery] = useState("");
  const [ritualStep, setRitualStep] = useState<1 | 2 | 3>(1);
  const [timelineQuery, setTimelineQuery] = useState("");
  const [timelineStatusFilter, setTimelineStatusFilter] = useState<
    "all" | "todo" | "in_progress" | "done" | "blocked" | "overdue"
  >("all");
  const [weeklyDraft, setWeeklyDraft] = useState({ p1: "", p2: "", p3: "" });
  const [retroDraft, setRetroDraft] = useState({ content: "", sentiment: "" });
  const [lens, setLens] = useState(DEFAULT_LENS);
  const [ownerIdsInput, setOwnerIdsInput] = useState("");
  const [nodeQuery, setNodeQuery] = useState("");
  const [selectedRef, setSelectedRef] = useState("");
  const [focusTaskRef, setFocusTaskRef] = useState("");
  const [deepLinkReady, setDeepLinkReady] = useState(false);
  const { user, setUser, authHydrated } = useAuthBootstrap();

  const isAdmin = String(user?.role || "").trim().toLowerCase() === "admin";
  const isManager = String(user?.role || "").trim().toLowerCase() === "manager";
  const canManageCycleSelection = isAdmin || isManager;
  const ritualReviewRange = useMemo(() => reviewWindow(), []);
  const effectiveCycleId = canManageCycleSelection
    ? cycleId
    : (resolvedCycle?.id ? String(resolvedCycle.id) : "");
  const parsedCycleId = useMemo(() => {
    const parsed = Number.parseInt(effectiveCycleId, 10);
    return Number.isFinite(parsed) && parsed > 0 ? parsed : null;
  }, [effectiveCycleId]);
  const effectiveOwnerIdsInput = isAdmin ? ownerIdsInput : "";
  const parsedOwnerIds = useMemo(() => parseOwnerIds(effectiveOwnerIdsInput), [effectiveOwnerIdsInput]);
  // `|| []` allocated a fresh array on every render whenever `value` was empty,
  // and this array is a dependency of the memo at the mindmap/tree boundary, so
  // that memo recomputed on every render. Memoized so the identity is stable.
  const selectedOwnerIds = useMemo(() => parsedOwnerIds.value || [], [parsedOwnerIds]);
  const {
    snapshotPending,
    snapshotError,
    snapshotPayload,
    clearSnapshot,
    loadSnapshotForUser,
  } = useSnapshotLifecycle({
    user,
    mode,
    parsedCycleId,
    ownerIds: parsedOwnerIds.value,
    ownerIdsError: parsedOwnerIds.error,
  });
  const leadershipInsights = useLeadershipInsights({
    mode,
    user,
    parsedCycleId,
    cycleLabel: cycleDisplayLabel(resolvedCycle),
  });
  const { leadershipMetrics, loadLeadershipMetricsSnapshot } = leadershipInsights;
  const {
    modeDataPending,
    modeDataError,
    weeklyPlanData,
    weeklyLogs,
    weeklyKrsNeedingCheckIn,
    weeklyReviewExperiments,
    dailyLogs,
    ritualKrs,
    ritualExperimentsByKr,
    ritualReviewExperiments,
    ritualReviewLogs,
    retroItems,
    timelineTasks,
    timelineLogs,
    loadModeData,
    refreshDashboardModeData,
    appendRitualExperiment,
  } = useAtlasModeData({
    mode,
    user,
    parsedCycleId,
    setWeeklyDraft,
    setRetroDraft,
    loadLeadershipMetricsSnapshot,
  });
  const {
    modeActionPending,
    modeActionMessage,
    modeActionError,
    handleWeeklyPlanSave,
    handleRetroCreate,
  } = useModeActions({
    user,
    parsedCycleId,
    weeklyDraft,
    retroDraft,
    setRetroDraft,
    loadModeData,
    startOfWeekIso,
    endOfWeekIso,
    toIsoStart,
    toIsoEnd,
  });
  const {
    ritualCheckInDrafts,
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
    ritualCheckInPending,
    handleRitualCheckInSubmit,
    ritualCheckInError,
    ritualCheckInMessage,
  } = useRitualActions({
    user,
    parsedCycleId,
    ritualKrs,
    ritualExperimentsByKr,
    loadModeData,
    loadSnapshotForUser,
    appendRitualExperiment,
  });
  const {
    adminCycles,
    adminCyclesPending,
    adminUsers,
    adminTeams,
    setAdminTeams,
    adminDataPending,
    adminCycleError,
    setAdminCycleError,
    adminDataError,
    setAdminDataError,
    adminAiHealth,
    adminPdfHealth,
    adminHealthPending,
    adminAuditSummary,
    adminAuditSummaryPending,
    adminAuditSummaryError,
    loadAdminCycles,
    loadAdminUsersAndTeams,
    loadAdminResources,
    loadAdminHealth,
    loadAdminAuditSummary,
  } = useAdminResources();
  const { refreshCycles: refreshSessionCycles } = useCyclesSource({
    user,
    setSessionCycles,
  });
  const { ownerFilterOptions, cycleOptions, sidebarItems } = useShellOptions({
    user,
    isAdmin,
    isManager,
    adminUsers,
    snapshotPayload,
    selectedOwnerIds,
    sessionCycles,
    resolvedCycle,
  });
  // Resolve the sign-out handler before the admin actions that can invalidate the
  // current session (an admin resetting their own password).
  const { accessReady, handleSignOut } = useShellAccessControl({
    authHydrated,
    deepLinkReady,
    user,
    isAdmin,
    isManager,
    mode,
    adminTab,
    setAdminTab,
    adminAiHealth,
    adminPdfHealth,
    adminAuditSummary,
    routerReplace,
    loadAdminResources,
    loadAdminHealth,
    loadAdminAuditSummary,
    setUser,
    clearSnapshot,
  });
  const {
    adminCycleMessage,
    setAdminCycleMessage,
    adminUserDraft,
    setAdminUserDraft,
    adminTeamDraft,
    setAdminTeamDraft,
    adminResetDraft,
    setAdminResetDraft,
    setAdminBackupFile,
    adminBackupConfirm,
    setAdminBackupConfirm,
    adminBackupRestoreResult,
    setAdminBackupRestoreResult,
    adminBackupPending,
    adminCreateCycleDraft,
    setAdminCreateCycleDraft,
    handleAdminBackupExport,
    handleAdminBackupRestore,
    handleAdminCreateUser,
    handleAdminToggleUserActive,
    handleAdminCreateTeam,
    handleAdminUpdateTeam,
    handleAdminDeleteTeam,
    handleAdminResetPassword,
    handleAdminCreateCycle,
    handleAdminSetCycleActive,
    handleAdminUpdateCycleOwner,
    handleAdminDeleteCycle,
  } = useAdminActions({
    user,
    isAdmin,
    isManager,
    adminUsers,
    setAdminCycleError,
    setAdminDataError,
    loadAdminCycles,
    adminCycles,
    loadAdminUsersAndTeams,
    loadAdminResources,
    onCycleActivated: (cycle) => {
      setResolvedCycle({
        id: cycle.id,
        title: cycle.title,
        start_date: cycle.start_date || null,
        end_date: cycle.end_date || null,
      });
      setCycleId(String(cycle.id));
    },
    refreshSessionCycles,
    onSelfPasswordReset: handleSignOut,
    toIsoStart,
    toIsoEnd,
  });
  const {
    reportExportPending,
    reportExportError,
    reportAiPending,
    reportAiError,
    reportAiSummary,
    handleReportExport,
    handleReportAiSummaryGenerate,
  } = useReportGeneration({
    user,
    mode,
    parsedCycleId,
    formatOptionalDate,
  });

  useModeStateReset({
    mode,
    setTimelineQuery,
    setTimelineStatusFilter,
    setDailyLogQuery,
    setRitualStep,
  });

  const {
    atlasRuntime,
    rollup,
    allScopeRefs,
    taskRefs,
    filteredRefs,
    selectedMeta,
    focusTaskMeta,
    focusTaskStartedAt,
    createContext,
  } = useAtlasViewData({
    snapshotPayload,
    lens,
    nodeQuery,
    selectedRef,
    focusTaskRef,
  });

  const {
    timelineRows,
    timelineWindow,
    timelineStatusCounts,
    timelineRowsFiltered,
  } = useTimelineRows({
    timelineTasks,
    snapshotPayload,
    timelineQuery,
    timelineStatusFilter,
  });

  const {
    ritualSubmittedCount,
    dailyLogsFiltered,
    dailyTotalMinutes,
    dailyAverageMinutes,
    dailyDeepWorkShare,
    dailyTopTasks,
    dailyTimeBands,
    weeklyTotalMinutes,
    weeklyAverageMinutes,
    weeklyTopTasks,
    weeklyPriorityCoverage,
  } = useModeMetrics({
    dailyLogQuery,
    dailyLogs,
    weeklyLogs,
    weeklyPlanData,
    ritualKrs,
    ritualCheckInMessage,
  });

  const dashboardMetrics = useDashboardMetrics({
    timelineRows,
    timelineStatusCounts,
    timelineLogs,
    leadershipMetrics,
  });

  const deepLinkQuery = useMemo(() => {
    const baseQuery = buildDeepLinkQuery({
      cycle: effectiveCycleId,
      mode,
      sel: selectedRef,
      ft: focusTaskRef,
      lens,
    });
    const params = new URLSearchParams(baseQuery);
    return params.toString();
  }, [effectiveCycleId, mode, selectedRef, focusTaskRef, lens]);
  const handleCycleIdChange = (nextCycleId: string): void => {
    setCycleId(nextCycleId);
    setResolvedCycle(null);
    clearSnapshot();
    setSelectedRef("");
    setFocusTaskRef("");
  };
  // A signed-in user who cannot manage cycles is redirected out of admin mode
  // (see useShellAccessControl). Do not rewrite the URL while that is pending.
  const adminRedirectPending = Boolean(user) && mode === "admin" && !canManageCycleSelection;
  useDeepLinkCycleBootstrap({
    user,
    canManageCycleSelection,
    suspendUrlSync: adminRedirectPending,
    parsedCycleId,
    resolvedCycle,
    sessionCycles,
    deepLinkReady,
    deepLinkQuery,
    setResolvedCycle,
    setCycleResolveError,
    setSessionCycles,
    setCycleId,
    setMode,
    setLens,
    setSelectedRef,
    setFocusTaskRef,
    setDeepLinkReady,
  });
  const { handleSidebarModeSelect, handleOpenTaskInAtlas } = useAtlasNavigation({
    routerReplace,
    cycleId: effectiveCycleId,
    selectedRef,
    focusTaskRef,
    lens,
    setMode,
    setSelectedRef,
    setFocusTaskRef,
  });

  const { mindmapPayload } = useMindmapData({ user, selectedMeta });

  const {
    aiSyncPending,
    aiSyncError,
    aiSyncMessage,
    aiSyncReport,
    aiSuggestPending,
    aiSuggestion,
    handleAiProgressSync,
    handleAiSuggestNextTask,
  } = useAiProgressAssist({
    user,
    parsedCycleId,
    atlasRuntime,
    allScopeRefs,
    taskRefs,
    loadSnapshotForUser,
    onTaskSuggested: (taskRef) => {
      setFocusTaskRef(taskRef);
      setSelectedRef(taskRef);
    },
  });
  const inspectorAuxData = useInspectorAuxData({
    user,
    selectedMeta,
    parsedCycleId,
    loadSnapshotForUser,
  });
  const inspectorNodeActions = useInspectorNodeActions({
    user,
    selectedMeta,
    parsedCycleId,
    createContext,
    focusTaskRef,
    loadSnapshotForUser,
    setSelectedRef,
    setFocusTaskRef,
  });
  const {
    createPending,
    createError,
    createMessage,
    createDraft,
    setCreateDraft,
    deleteError,
    deleteMessage,
    handleNodeCreate,
  } = inspectorNodeActions;
  const {
    inspectorModalOpen,
    createModalOpen,
    createModalContext,
    openInspector,
    closeInspector,
    openCreateModalForParent,
    openCreateGoalModal,
    closeCreateModal,
  } = useShellModals({
    atlasRuntime,
    setSelectedRef,
    setCreateDraft,
  });
  useSelectionFocusSync({
    atlasRuntime,
    selectedRef,
    setSelectedRef,
    taskRefs,
    focusTaskRef,
    setFocusTaskRef,
    selectedMeta,
    cycleId,
    setCreateDraft,
  });

  const {
    timerPending,
    timerSummary,
    setTimerSummary,
    timerError,
    timerMessage,
    timerModalOpen,
    setTimerModalOpen,
    focusTaskRunning,
    activeTimerStartedAt,
    activeTimerElapsedSeconds,
    handleTimerStart,
    handleTimerStop,
  } = useTimerSession({
    user,
    focusTaskId: focusTaskMeta?.id ?? null,
    focusTaskStartedAt,
    parsedCycleId,
    mode,
    loadSnapshotForUser,
    refreshDashboardModeData,
  });

  if (!accessReady || !user) {
    return (
      <ShellAccessGate
        accessReady={false}
        pendingMessage={
          !authHydrated
            ? "Loading session..."
            : !user
              ? "Redirecting to login..."
              : "Checking workspace access..."
        }
      />
    );
  }

  return (
    <ShellAccessGate
      accessReady={accessReady}
      pendingMessage={
        !authHydrated
          ? "Loading session..."
          : !user
            ? "Redirecting to login..."
            : "Checking workspace access..."
      }
    >
    <main className="page-shell">
      <div className="spa-shell-layout">
        <ShellSidebar
          user={user}
          isAdmin={isAdmin}
          mode={mode}
          sidebarItems={sidebarItems}
          onSelectMode={handleSidebarModeSelect}
          onSignOut={handleSignOut}
          taskRefs={taskRefs}
          atlasRuntime={atlasRuntime}
          focusTaskRef={focusTaskRef}
          onFocusTaskRefChange={setFocusTaskRef}
          focusTaskMeta={focusTaskMeta}
          focusTaskRunning={focusTaskRunning}
          onOpenTimerModal={() => setTimerModalOpen(true)}
          onStartTimer={handleTimerStart}
          timerPending={timerPending}
          timerError={timerError}
          timerMessage={timerMessage}
          aiSuggestPending={aiSuggestPending}
          aiSuggestion={aiSuggestion}
          onSuggestNextTask={() => {
            void handleAiSuggestNextTask();
          }}
        />
        <div style={{ paddingTop: "0.4rem" }}>

      {mode === "atlas" ? (
      <>
      {(isAdmin || isManager) && resolvedCycle && resolvedCycle.is_active === false ? (
        <div
          role="status"
          style={{
            marginBottom: "0.6rem",
            padding: "0.5rem 0.75rem",
            border: "1px solid var(--warning, #b58900)",
            borderRadius: "0.4rem",
            background: "rgba(181, 137, 0, 0.12)",
            fontSize: "0.82rem",
          }}
        >
          ⚠ Viewing inactive cycle “{resolvedCycle.title || `#${resolvedCycle.id}`}”.
          This is historical data — it is not the current active period.
        </div>
      ) : null}
      <AtlasModeControlsPanel
        cycleLabel={cycleDisplayLabel(resolvedCycle)}
        snapshotPending={snapshotPending}
        cycleId={effectiveCycleId}
        cycleOptions={cycleOptions}
        canManageCycleSelection={canManageCycleSelection}
        canInspectAllCycles={isAdmin}
        onCycleIdChange={handleCycleIdChange}
        ownerIdsInput={ownerIdsInput}
        onOwnerIdsInputChange={setOwnerIdsInput}
        canManageOwnerFilter={isAdmin}
        ownerFilterOptions={ownerFilterOptions}
        selectedOwnerIds={selectedOwnerIds}
        lens={lens}
        onLensChange={setLens}
        parsedOwnerIdsError={parsedOwnerIds.error}
        cycleResolveError={cycleResolveError}
        snapshotError={snapshotError}
      />
      <section className="atlas-parity-panel" style={{ marginTop: "0.9rem" }}>
        <AtlasFocusMapPanel
          filteredRefs={filteredRefs}
          atlasIndex={atlasRuntime?.index || null}
          atlasRoots={atlasRuntime?.roots || []}
          selectedRef={selectedRef}
          onSelectRef={(ref: string) => {
            setSelectedRef(ref);
          }}
          onOpenRef={openInspector}
          onAddChild={openCreateModalForParent}
          onCreateGoal={openCreateGoalModal}
          nodeQuery={nodeQuery}
          onNodeQueryChange={setNodeQuery}
          hasSnapshotPayload={Boolean(snapshotPayload)}
          nodeTagForType={(type: string) => TYPE_TAG[type as keyof typeof TYPE_TAG] || "N"}
        />

        <InspectorAiAssistPanel
          aiSyncPending={aiSyncPending}
          hasUser={Boolean(user)}
          hasAtlasRuntime={Boolean(atlasRuntime)}
          aiSyncReport={aiSyncReport}
          aiSyncError={aiSyncError}
          aiSyncMessage={aiSyncMessage}
          onRunAiSync={() => {
            void handleAiProgressSync(false);
          }}
        />
      </section>

      </>
      ) : mode === "admin" ? (
      <AdminModePanel
        isAdmin={isAdmin}
        isManager={isManager}
        adminTab={adminTab}
        setAdminTab={setAdminTab}
        adminCreateCycleDraft={adminCreateCycleDraft}
        setAdminCreateCycleDraft={setAdminCreateCycleDraft}
        onAdminCreateCycle={handleAdminCreateCycle}
        adminUserDraft={adminUserDraft}
        setAdminUserDraft={setAdminUserDraft}
        onAdminCreateUser={handleAdminCreateUser}
        adminTeamDraft={adminTeamDraft}
        setAdminTeamDraft={setAdminTeamDraft}
        onAdminCreateTeam={handleAdminCreateTeam}
        adminResetDraft={adminResetDraft}
        setAdminResetDraft={setAdminResetDraft}
        onAdminResetPassword={handleAdminResetPassword}
        adminBackupPending={adminBackupPending}
        onAdminBackupExport={handleAdminBackupExport}
        setAdminBackupFile={setAdminBackupFile}
        setAdminBackupRestoreResult={setAdminBackupRestoreResult}
        adminBackupConfirm={adminBackupConfirm}
        setAdminBackupConfirm={setAdminBackupConfirm}
        onAdminBackupRestore={handleAdminBackupRestore}
        adminBackupRestoreResult={adminBackupRestoreResult}
        formatOptionalDate={formatOptionalDate}
        adminHealthPending={adminHealthPending}
        onLoadAdminHealthConfig={() => {
          if (!user) {
            return;
          }
          void loadAdminHealth(user, false);
        }}
        onLoadAdminHealthLive={() => {
          if (!user) {
            return;
          }
          void loadAdminHealth(user, true);
        }}
        adminAuditSummary={adminAuditSummary}
        adminAuditSummaryPending={adminAuditSummaryPending}
        adminAuditSummaryError={adminAuditSummaryError}
        onLoadAdminAuditSummary={() => {
          if (!user) {
            return;
          }
          void loadAdminAuditSummary(user);
        }}
        adminAiHealth={adminAiHealth}
        adminPdfHealth={adminPdfHealth}
        adminCyclesPending={adminCyclesPending}
        adminDataPending={adminDataPending}
        adminCycleError={adminCycleError}
        adminDataError={adminDataError}
        adminCycleMessage={adminCycleMessage}
        setAdminCycleMessage={setAdminCycleMessage}
        adminCycles={adminCycles}
        onAdminSetCycleActive={handleAdminSetCycleActive}
        onAdminUpdateCycleOwner={handleAdminUpdateCycleOwner}
        onAdminDeleteCycle={handleAdminDeleteCycle}
        cyclePeriodLabel={cyclePeriodLabel}
        toDateInputValue={toDateInputValue}
        adminUsers={adminUsers}
        onAdminToggleUserActive={handleAdminToggleUserActive}
        adminTeams={adminTeams}
        setAdminTeams={setAdminTeams}
        onAdminUpdateTeam={handleAdminUpdateTeam}
        onAdminDeleteTeam={handleAdminDeleteTeam}
      />
      ) : (
      <section className="panel" style={{ marginTop: "0.9rem", padding: "0.9rem" }}>
        <p className="kicker">{modeDisplayLabel(mode)}</p>
        <h2 style={{ margin: "0.1rem 0 0.45rem", fontSize: "1.05rem" }}>
          {mode === "dashboard" ? "Dashboard Workspace" : "Workspace View"}
        </h2>
        {modeDataPending ? <p style={{ margin: "0.2rem 0 0", color: "var(--ink-soft)" }}>Loading...</p> : null}
        {modeDataError ? <p style={{ margin: "0.2rem 0 0", color: "var(--error)" }}>{modeDataError}</p> : null}
        {modeActionError ? <p style={{ margin: "0.2rem 0 0", color: "var(--error)" }}>{modeActionError}</p> : null}
        {modeActionMessage ? <p style={{ margin: "0.2rem 0 0", color: "var(--accent)" }}>{modeActionMessage}</p> : null}

        {mode === "dashboard" ? (
          <DashboardModePanel
            cycleLabel={cycleDisplayLabel(resolvedCycle)}
            rollup={rollup}
            dashboard={dashboardMetrics}
            timelineStatusCounts={timelineStatusCounts}
            timelineRowCount={timelineRows.length}
            timelineTaskCount={timelineTasks.length}
            timelineLogCount={timelineLogs.length}
            leadership={leadershipInsights}
            canViewLeadership={isAdmin || String(user.role || "").toLowerCase() === "manager"}
            parsedCycleId={parsedCycleId}
            user={user}
          />
        ) : null}

        {mode === "weekly" ? (
          <WeeklyModePanel
            weekRangeLabel={`${startOfWeekIso()} to ${endOfWeekIso()}`}
            cycleLabel={cycleDisplayLabel(resolvedCycle)}
            reportExportPending={reportExportPending}
            reportAiPending={reportAiPending}
            reportExportError={reportExportError}
            reportAiError={reportAiError}
            onReportExport={(format: "pdf" | "html") => {
              void handleReportExport(format);
            }}
            onGenerateAiSummary={() => {
              void handleReportAiSummaryGenerate();
            }}
            weeklyTotalMinutes={weeklyTotalMinutes}
            weeklySessionCount={weeklyLogs.length}
            weeklyAverageMinutes={weeklyAverageMinutes}
            weeklyPriorityCoverage={weeklyPriorityCoverage}
            weeklyKrsNeedingCheckInCount={weeklyKrsNeedingCheckIn.length}
            reportAiSummary={reportAiSummary}
            weeklyPlanData={weeklyPlanData}
            weeklyDraft={weeklyDraft}
            setWeeklyDraft={setWeeklyDraft}
            onSaveWeeklyPlan={() => {
              void handleWeeklyPlanSave();
            }}
            modeActionPending={modeActionPending}
            weeklyTopTasks={weeklyTopTasks}
            weeklyKrsNeedingCheckIn={weeklyKrsNeedingCheckIn}
            weeklyReviewExperiments={weeklyReviewExperiments}
          />
        ) : null}

        {mode === "daily" ? (
          <DailyModePanel
            todayLabel={new Date().toLocaleDateString()}
            cycleLabel={cycleDisplayLabel(resolvedCycle)}
            reportExportPending={reportExportPending}
            reportAiPending={reportAiPending}
            reportExportError={reportExportError}
            reportAiError={reportAiError}
            onReportExport={(format: "pdf" | "html") => {
              void handleReportExport(format);
            }}
            onGenerateAiSummary={() => {
              void handleReportAiSummaryGenerate();
            }}
            dailyLogsFiltered={dailyLogsFiltered}
            dailyTotalMinutes={dailyTotalMinutes}
            dailyAverageMinutes={dailyAverageMinutes}
            dailyDeepWorkShare={dailyDeepWorkShare}
            reportAiSummary={reportAiSummary}
            dailyLogQuery={dailyLogQuery}
            onDailyLogQueryChange={setDailyLogQuery}
            dailyTimeBands={dailyTimeBands}
            dailyTopTasks={dailyTopTasks}
            formatOptionalDate={formatOptionalDate}
          />
        ) : null}

        {mode === "ritual" ? (
          <RitualModePanel
            ritualStep={ritualStep}
            setRitualStep={setRitualStep}
            cycleLabel={cycleDisplayLabel(resolvedCycle)}
            ritualKrs={ritualKrs}
            ritualSubmittedCount={ritualSubmittedCount}
            ritualReviewLogs={ritualReviewLogs}
            ritualReviewExperiments={ritualReviewExperiments}
            toDateShortLabel={toDateShortLabel}
            ritualReviewRange={ritualReviewRange}
            retroDraft={retroDraft}
            setRetroDraft={setRetroDraft}
            handleRetroCreate={handleRetroCreate}
            startOfWeekIso={startOfWeekIso}
            modeActionPending={modeActionPending}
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
            weeklyPlanData={weeklyPlanData}
            weeklyDraft={weeklyDraft}
            setWeeklyDraft={setWeeklyDraft}
            handleWeeklyPlanSave={handleWeeklyPlanSave}
            endOfWeekIso={endOfWeekIso}
          />
        ) : null}

        {mode === "retrobox" ? (
          <RetroboxModePanel
            retroDraft={retroDraft}
            onRetroDraftChange={(patch: Partial<{ content: string; sentiment: string }>) => {
              setRetroDraft((prev) => ({ ...prev, ...patch }));
            }}
            modeActionPending={modeActionPending}
            onAddRetrospective={() => {
              void handleRetroCreate();
            }}
            retroItems={retroItems}
            formatOptionalDate={formatOptionalDate}
          />
        ) : null}

        {mode === "timeline" ? (
          <TimelineModePanel
            timelineRows={timelineRows}
            timelineRowsFiltered={timelineRowsFiltered}
            timelineStatusCounts={timelineStatusCounts}
            timelineQuery={timelineQuery}
            onTimelineQueryChange={setTimelineQuery}
            timelineStatusFilter={timelineStatusFilter}
            onTimelineStatusFilterChange={setTimelineStatusFilter}
            timelineWindow={timelineWindow}
            timelineLogs={timelineLogs}
            timelineStatusLabel={timelineStatusLabel}
            toDateShortLabel={toDateShortLabel}
            formatOptionalDate={formatOptionalDate}
            onOpenTaskInAtlas={handleOpenTaskInAtlas}
          />
        ) : null}
      </section>
      )}
        </div>
      </div>
      {inspectorModalOpen && selectedMeta && atlasRuntime ? (
        <AtlasInspectorModal
          selectedMeta={selectedMeta}
          atlasRuntime={atlasRuntime}
          mindmapPayload={mindmapPayload}
          user={user}
          nodeActions={inspectorNodeActions}
          aux={inspectorAuxData}
          onClose={closeInspector}
        />
      ) : null}

      {createModalOpen ? (
        <AtlasCreateNodeModal
          createDraft={createDraft}
          setCreateDraft={setCreateDraft}
          createContext={createModalContext}
          cycleLabel={cycleDisplayLabel(resolvedCycle)}
          createPending={createPending}
          hasUser={Boolean(user)}
          createError={createError}
          createMessage={createMessage}
          deleteError={deleteError}
          deleteMessage={deleteMessage}
          onClose={closeCreateModal}
          onCreateNode={handleNodeCreate}
        />
      ) : null}

      {timerModalOpen && focusTaskRunning ? (
        <AtlasTimerModal
          focusTaskMeta={focusTaskMeta}
          user={user}
          activeTimerStartedAt={activeTimerStartedAt}
          activeTimerElapsedSeconds={activeTimerElapsedSeconds}
          timerSummary={timerSummary}
          setTimerSummary={setTimerSummary}
          timerPending={timerPending}
          timerError={timerError}
          timerMessage={timerMessage}
          handleTimerStop={handleTimerStop}
          onClose={() => setTimerModalOpen(false)}
        />
      ) : null}
    </main>
    </ShellAccessGate>
  );
}
