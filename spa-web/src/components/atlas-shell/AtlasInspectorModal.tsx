"use client";

import { useMemo } from "react";

import type { AuthUser } from "@/lib/api";
import { nodeTypeLabel, type AtlasIndexNode } from "@/lib/atlas";
import InspectorAlignmentPanel from "@/components/atlas-shell/InspectorAlignmentPanel";
import InspectorEditAnalysisPanel from "@/components/atlas-shell/InspectorEditAnalysisPanel";
import InspectorTaskWorkHistoryPanel from "@/components/atlas-shell/InspectorTaskWorkHistoryPanel";
import type useInspectorAuxData from "@/components/atlas-shell/useInspectorAuxData";
import type useInspectorNodeActions from "@/components/atlas-shell/useInspectorNodeActions";
import type { AtlasRuntime } from "@/components/atlas-shell/useAtlasViewData";
import { selectedNodeDetails } from "@/components/atlas-shell/inspectorDetails";
import {
  formatOptionalDate,
  formatOptionalNumber,
} from "@/components/atlas-shell/shellDateUtils";
import {
  buildMindmapTree,
  findMindmapNodeTitle,
  isGenericIndexedTitle,
} from "@/components/atlas-shell/shellMindmapUtils";

type AtlasInspectorModalProps = {
  selectedMeta: AtlasIndexNode;
  atlasRuntime: AtlasRuntime;
  mindmapPayload: Record<string, unknown> | null;
  user: AuthUser | null;
  nodeActions: ReturnType<typeof useInspectorNodeActions>;
  aux: ReturnType<typeof useInspectorAuxData>;
  onClose: () => void;
};

export default function AtlasInspectorModal({
  selectedMeta,
  atlasRuntime,
  mindmapPayload,
  user,
  nodeActions,
  aux,
  onClose,
}: AtlasInspectorModalProps) {
  const {
    inspectPending,
    inspectError,
    inspectMessage,
    inspectAnalysisPending,
    inspectAnalysisError,
    inspectAnalysis,
    inspectDraft,
    setInspectDraft,
    deletePending,
    deleteError,
    deleteMessage,
    handleInspectorRunAnalysis,
    handleInspectorSave,
    handleNodeDelete,
  } = nodeActions;
  const {
    alignmentContext,
    alignmentPending,
    alignmentError,
    alignmentTargetObjectiveId,
    alignmentDirection,
    alignmentType,
    setAlignmentTargetObjectiveId,
    setAlignmentDirection,
    setAlignmentType,
    inspectTaskWorkLogsPending,
    inspectTaskWorkLogsError,
    inspectTaskWorkLogPendingId,
    inspectTaskWorkLogsActionError,
    inspectTaskWorkLogsActionMessage,
    inspectTaskWorkHistoryRows,
    handleInspectorDeleteWorkLog,
    handleAlignmentCreate,
    handleAlignmentDelete,
    objLinkDirection,
    setObjLinkDirection,
    objLinkTargetId,
    setObjLinkTargetId,
    objLinkPending,
    objLinkError,
    handleObjectiveAlignmentLinkCreate,
    handleObjectiveAlignmentLinkDelete,
  } = aux;

  const mindmapTree = useMemo(() => {
    if (!mindmapPayload) {
      return null;
    }
    return buildMindmapTree(
      (mindmapPayload as Record<string, unknown>).node,
      (mindmapPayload as Record<string, unknown>).node_type,
    );
  }, [mindmapPayload]);

  const selectedInspectorTitle = useMemo(() => {
    const baseTitle = String(selectedMeta.title || "").trim();
    if (baseTitle && !isGenericIndexedTitle(baseTitle, selectedMeta.type, selectedMeta.id)) {
      return baseTitle;
    }
    const nodePayloadTitle = String((selectedMeta.node as { title?: unknown }).title || "").trim();
    if (
      nodePayloadTitle &&
      !isGenericIndexedTitle(nodePayloadTitle, selectedMeta.type, selectedMeta.id)
    ) {
      return nodePayloadTitle;
    }
    const mindmapTitle = findMindmapNodeTitle(mindmapTree, selectedMeta.type, selectedMeta.id);
    if (mindmapTitle && !isGenericIndexedTitle(mindmapTitle, selectedMeta.type, selectedMeta.id)) {
      return mindmapTitle;
    }
    return baseTitle || `${nodeTypeLabel(selectedMeta.type)} ${selectedMeta.id}`;
  }, [mindmapTree, selectedMeta]);

  return (
    <div className="timer-modal-overlay" role="dialog" aria-modal="true" aria-label="Inspector">
      <div className="timer-modal panel" style={{ maxWidth: "28rem", maxHeight: "85vh", overflowY: "auto" }}>
        <div className="timer-modal-head">
          <div>
            <p className="kicker" style={{ margin: 0 }}>Inspector</p>
            <h3 style={{ margin: "0.12rem 0 0" }}>
              {selectedInspectorTitle}
            </h3>
          </div>
          <button
            className="primary-button"
            type="button"
            onClick={onClose}
          >
            Close
          </button>
        </div>

        <p style={{ margin: "0.4rem 0 0", color: "var(--ink-soft)", fontSize: "0.82rem", minHeight: "2rem" }}>
          {selectedMeta.description || "No description."}
        </p>

        <div className="atlas-progress-wrap" style={{ marginTop: "0.5rem" }}>
          <div className="atlas-progress-track">
            <div
              className="atlas-progress-fill"
              style={{ width: `${Math.max(0, Math.min(100, selectedMeta.progress))}%` }}
            />
          </div>
          <span className="atlas-progress-label">Progress {selectedMeta.progress}%</span>
        </div>

        <p style={{ margin: "0.4rem 0 0", fontSize: "0.82rem", color: "var(--ink-soft)" }}>
          Owner: {selectedMeta.ownerName}
        </p>
        <p style={{ margin: "0.2rem 0 0", fontSize: "0.78rem", color: "var(--ink-soft)" }}>
          Path: {selectedMeta.path.map((ref) => atlasRuntime.index[ref]?.title || ref).join(" > ")}
        </p>

        <InspectorEditAnalysisPanel
          inspectDraft={inspectDraft}
          onInspectDraftChange={(patch) => {
            setInspectDraft((prev) => ({ ...prev, ...patch }));
          }}
          onInspectorSave={handleInspectorSave}
          inspectPending={inspectPending}
          hasUser={Boolean(user)}
          onNodeDelete={() => {
            void handleNodeDelete();
            onClose();
          }}
          deletePending={deletePending}
          deleteError={deleteError}
          deleteMessage={deleteMessage}
          selectedTypeLabel={nodeTypeLabel(selectedMeta.type)}
          selectedNodeType={selectedMeta.type}
          inspectError={inspectError}
          inspectMessage={inspectMessage}
          inspectAnalysis={inspectAnalysis}
          onRunAnalysis={selectedMeta.type === "KEY_RESULT" ? () => {
            void handleInspectorRunAnalysis();
          } : undefined}
          inspectAnalysisPending={inspectAnalysisPending}
          inspectAnalysisError={inspectAnalysisError}
        />

        <dl className="atlas-kv-grid">
          {selectedNodeDetails(selectedMeta, { formatOptionalDate, formatOptionalNumber }).map(([label, value]) => (
            <div key={`${label}-${value}`}>
              <dt>{label}</dt>
              <dd>{value}</dd>
            </div>
          ))}
        </dl>

        {selectedMeta.type === "INITIATIVE" || selectedMeta.type === "TASK" ? (
          <InspectorTaskWorkHistoryPanel
            inspectTaskWorkLogsPending={inspectTaskWorkLogsPending}
            inspectTaskWorkLogsError={inspectTaskWorkLogsError}
            inspectTaskWorkLogsActionError={inspectTaskWorkLogsActionError}
            inspectTaskWorkLogsActionMessage={inspectTaskWorkLogsActionMessage}
            inspectTaskWorkHistoryRows={inspectTaskWorkHistoryRows}
            inspectTaskWorkLogPendingId={inspectTaskWorkLogPendingId}
            hasUser={Boolean(user)}
            formatOptionalDate={formatOptionalDate}
            onDeleteWorkLog={(workLogId) => {
              void handleInspectorDeleteWorkLog(workLogId);
            }}
          />
        ) : null}

        {selectedMeta.type === "OBJECTIVE" ? (
          <InspectorAlignmentPanel
            alignmentPending={alignmentPending}
            alignmentError={alignmentError}
            alignmentContext={alignmentContext}
            alignmentDirection={alignmentDirection}
            alignmentTargetObjectiveId={alignmentTargetObjectiveId}
            alignmentType={alignmentType}
            onAlignmentDirectionChange={setAlignmentDirection}
            onAlignmentTargetObjectiveIdChange={setAlignmentTargetObjectiveId}
            onAlignmentTypeChange={setAlignmentType}
            onAlignmentCreate={() => {
              void handleAlignmentCreate();
            }}
            onAlignmentDelete={(edgeId) => {
              void handleAlignmentDelete(edgeId);
            }}
            objLinkDirection={objLinkDirection}
            objLinkTargetId={objLinkTargetId}
            objLinkPending={objLinkPending}
            objLinkError={objLinkError}
            onObjLinkDirectionChange={setObjLinkDirection}
            onObjLinkTargetIdChange={setObjLinkTargetId}
            onObjLinkCreate={() => {
              void handleObjectiveAlignmentLinkCreate();
            }}
            onObjLinkDelete={(linkId) => {
              void handleObjectiveAlignmentLinkDelete(linkId);
            }}
          />
        ) : null}
      </div>
    </div>
  );
}
