"use client";

import type { Dispatch, SetStateAction } from "react";

import InspectorManageNodesPanel from "@/components/atlas-shell/InspectorManageNodesPanel";
import { createTypeLabel } from "@/components/atlas-shell/nodeMutation";
import type { NodeCreateDraft } from "@/components/atlas-shell/useInspectorNodeActions";

type CreateContext = {
  goalId: number | null;
  objectiveId: number | null;
  keyResultId: number | null;
};

type AtlasCreateNodeModalProps = {
  createDraft: NodeCreateDraft;
  setCreateDraft: Dispatch<SetStateAction<NodeCreateDraft>>;
  createContext: CreateContext;
  cycleLabel: string;
  createPending: boolean;
  hasUser: boolean;
  createError: string;
  createMessage: string;
  deleteError: string;
  deleteMessage: string;
  onClose: () => void;
  onCreateNode: () => Promise<void>;
};

export default function AtlasCreateNodeModal({
  createDraft,
  setCreateDraft,
  createContext,
  cycleLabel,
  createPending,
  hasUser,
  createError,
  createMessage,
  deleteError,
  deleteMessage,
  onClose,
  onCreateNode,
}: AtlasCreateNodeModalProps) {
  const canCreateForContext = Boolean(
    createDraft.createType === "goal" ||
    (createDraft.createType === "objective" && createContext.goalId) ||
    (createDraft.createType === "key_result" && createContext.objectiveId) ||
    ((createDraft.createType === "initiative" || createDraft.createType === "task") &&
      createContext.keyResultId),
  );

  return (
    <div className="timer-modal-overlay" role="dialog" aria-modal="true" aria-label="Create node">
      <div className="timer-modal panel" style={{ maxWidth: "28rem", maxHeight: "85vh", overflowY: "auto" }}>
        <div className="timer-modal-head">
          <div>
            <p className="kicker" style={{ margin: 0 }}>Manage Nodes</p>
            <h3 style={{ margin: "0.12rem 0 0" }}>
              Create {createTypeLabel(createDraft.createType)}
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

        <InspectorManageNodesPanel
          createDraft={createDraft}
          onCreateDraftChange={(patch) => {
            setCreateDraft((prev) => ({ ...prev, ...patch }));
          }}
          createContext={createContext}
          canCreateForContext={canCreateForContext}
          createTypeLocked={true}
          createTypeLabel={createTypeLabel}
          cycleLabel={cycleLabel}
          onCreateNode={() => {
            void onCreateNode().then(() => {
              onClose();
            });
          }}
          createPending={createPending}
          hasUser={hasUser}
          createError={createError}
          createMessage={createMessage}
          deleteError={deleteError}
          deleteMessage={deleteMessage}
        />
      </div>
    </div>
  );
}
