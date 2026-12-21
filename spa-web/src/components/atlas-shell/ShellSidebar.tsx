"use client";

import type { AuthUser } from "@/lib/api";
import type { AtlasIndexNode } from "@/lib/atlas";
import SidebarAccountCard from "@/components/atlas-shell/SidebarAccountCard";
import type useAtlasViewData from "@/components/atlas-shell/useAtlasViewData";
import type { AiTaskSuggestion } from "@/components/atlas-shell/useAiProgressAssist";
import { normalizeFocusTaskRef } from "@/lib/deeplink";

type ShellSidebarProps = {
  user: AuthUser;
  isAdmin: boolean;
  mode: string;
  sidebarItems: { id: string; label: string; mode: string }[];
  onSelectMode: (mode: string) => void;
  onSignOut: () => void;
  taskRefs: string[];
  atlasRuntime: ReturnType<typeof useAtlasViewData>["atlasRuntime"];
  focusTaskRef: string;
  onFocusTaskRefChange: (value: string) => void;
  focusTaskMeta: AtlasIndexNode | null;
  focusTaskRunning: boolean;
  onOpenTimerModal: () => void;
  onStartTimer: () => void | Promise<void>;
  timerPending: boolean;
  timerError: string;
  timerMessage: string;
  aiSuggestPending: boolean;
  aiSuggestion: AiTaskSuggestion | null;
  onSuggestNextTask: () => void;
};

export default function ShellSidebar({
  user,
  isAdmin,
  mode,
  sidebarItems,
  onSelectMode,
  onSignOut,
  taskRefs,
  atlasRuntime,
  focusTaskRef,
  onFocusTaskRefChange,
  focusTaskMeta,
  focusTaskRunning,
  onOpenTimerModal,
  onStartTimer,
  timerPending,
  timerError,
  timerMessage,
  aiSuggestPending,
  aiSuggestion,
  onSuggestNextTask,
}: ShellSidebarProps) {
  return (
    <aside className="panel spa-shell-sidebar">
      <div
        style={{
          marginTop: "0.1rem",
          border: "1px solid var(--line)",
          borderRadius: 10,
          padding: "0.55rem 0.58rem",
          background: "var(--surface-alt)",
        }}
      >
        <p className="kicker" style={{ margin: 0 }}>
          Initiative Timer
        </p>
        <label
          htmlFor="focus-task-ref"
          style={{ fontSize: "0.78rem", color: "var(--ink-soft)", display: "block", marginTop: "0.3rem" }}
        >
          Active Initiative
        </label>
        <select
          id="focus-task-ref"
          className="input"
          value={focusTaskRef}
          onChange={(event) => onFocusTaskRefChange(normalizeFocusTaskRef(event.target.value))}
          style={{ marginTop: "0.2rem" }}
        >
          <option value="">None</option>
          {taskRefs.map((taskRef) => {
            const taskMeta = atlasRuntime?.index[taskRef];
            if (!taskMeta) {
              return null;
            }
            return (
              <option key={taskRef} value={taskRef}>
                {taskMeta.title} ({taskRef})
              </option>
            );
          })}
        </select>

        <p style={{ margin: "0.28rem 0 0.2rem", fontSize: "0.82rem", color: "var(--ink-soft)" }}>
          Target: {focusTaskMeta ? `${focusTaskMeta.title} (#${focusTaskMeta.id})` : "No initiative selected"}
        </p>
        {focusTaskMeta ? (
          <p style={{ margin: "0 0 0.3rem", fontSize: "0.8rem", color: "var(--ink-soft)" }}>
            Timer status: {focusTaskRunning ? "Running" : "Stopped"}
          </p>
        ) : null}

        {focusTaskRunning ? (
          <button
            className="primary-button"
            type="button"
            onClick={onOpenTimerModal}
            disabled={!user || !focusTaskMeta}
            style={{ width: "100%" }}
          >
            Open timer modal
          </button>
        ) : (
          <button
            className="primary-button"
            type="button"
            onClick={() => {
              void onStartTimer();
            }}
            disabled={timerPending || !user || !focusTaskMeta}
            style={{ width: "100%" }}
          >
            {timerPending ? "Working..." : "Start timer"}
          </button>
        )}

        {timerError ? (
          <p style={{ margin: "0.36rem 0 0", color: "var(--error)", fontSize: "0.82rem" }}>{timerError}</p>
        ) : null}
        {timerMessage ? (
          <p style={{ margin: "0.36rem 0 0", color: "var(--accent)", fontSize: "0.82rem" }}>{timerMessage}</p>
        ) : null}

        <button
          className="primary-button"
          type="button"
          onClick={() => onSuggestNextTask()}
          disabled={aiSuggestPending || !user || taskRefs.length === 0}
          style={{ width: "100%", marginTop: "0.36rem" }}
        >
          {aiSuggestPending ? "Suggesting..." : "Suggest Next Initiative"}
        </button>
        {aiSuggestion ? (
          <p style={{ margin: "0.34rem 0 0", fontSize: "0.8rem", color: "var(--ink-soft)" }}>
            Suggested: {aiSuggestion.taskRef}
            {aiSuggestion.confidence !== null ? ` (${aiSuggestion.confidence}%)` : ""}
            {aiSuggestion.reason ? ` — ${aiSuggestion.reason}` : ""}
          </p>
        ) : null}
      </div>
      <h2 style={{ margin: "0.65rem 0 0.65rem", fontSize: "1.05rem" }}>Workspace</h2>
      <div className="spa-sidebar-links">
        {sidebarItems.map((item) => {
          const isActive = mode === item.mode;
          return (
            <button
              key={item.id}
              type="button"
              className="spa-sidebar-link"
              aria-current={isActive ? "page" : undefined}
              onClick={() => onSelectMode(item.mode)}
            >
              <span>{item.label}</span>
            </button>
          );
        })}
      </div>
      <SidebarAccountCard user={user} isAdmin={isAdmin} onSignOut={onSignOut} />
    </aside>
  );
}
