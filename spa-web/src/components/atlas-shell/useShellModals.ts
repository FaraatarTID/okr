"use client";

import {
  useCallback,
  useMemo,
  useState,
  type Dispatch,
  type SetStateAction,
} from "react";

import type { AtlasRuntime } from "@/components/atlas-shell/useAtlasViewData";
import type { NodeCreateDraft } from "@/components/atlas-shell/useInspectorNodeActions";

type UseShellModalsInput = {
  atlasRuntime: AtlasRuntime | null;
  setSelectedRef: Dispatch<SetStateAction<string>>;
  setCreateDraft: Dispatch<SetStateAction<NodeCreateDraft>>;
};

type CreateContext = {
  goalId: number | null;
  objectiveId: number | null;
  keyResultId: number | null;
};

export default function useShellModals({
  atlasRuntime,
  setSelectedRef,
  setCreateDraft,
}: UseShellModalsInput) {
  const [inspectorModalOpen, setInspectorModalOpen] = useState(false);
  const [createModalOpen, setCreateModalOpen] = useState(false);
  const [createModalParentRef, setCreateModalParentRef] = useState("");

  const openInspector = useCallback(
    (ref: string) => {
      setSelectedRef(ref);
      setInspectorModalOpen(true);
    },
    [setSelectedRef],
  );

  const closeInspector = useCallback(() => setInspectorModalOpen(false), []);

  const openCreateModalForParent = useCallback(
    (parentRef: string) => {
      const parentMeta = atlasRuntime?.index[parentRef];
      if (parentMeta) {
        setCreateDraft((prev) => ({
          ...prev,
          createType:
            parentMeta.type === "GOAL"
              ? "objective"
              : parentMeta.type === "OBJECTIVE"
                ? "key_result"
                : "initiative",
        }));
      }
      setCreateModalParentRef(parentRef);
      setCreateModalOpen(true);
    },
    [atlasRuntime, setCreateDraft],
  );

  const openCreateGoalModal = useCallback(() => {
    setCreateDraft((prev) => ({ ...prev, createType: "goal" }));
    setCreateModalParentRef("");
    setCreateModalOpen(true);
  }, [setCreateDraft]);

  const closeCreateModal = useCallback(() => setCreateModalOpen(false), []);

  const createModalContext = useMemo<CreateContext>(() => {
    if (!createModalParentRef || !atlasRuntime) {
      return { goalId: null, objectiveId: null, keyResultId: null };
    }
    const parentMeta = atlasRuntime.index[createModalParentRef];
    if (!parentMeta) {
      return { goalId: null, objectiveId: null, keyResultId: null };
    }
    const type = parentMeta.type;
    return {
      goalId: type === "GOAL" ? parentMeta.id : null,
      objectiveId: type === "OBJECTIVE" ? parentMeta.id : null,
      keyResultId: type === "KEY_RESULT" ? parentMeta.id : null,
    };
  }, [createModalParentRef, atlasRuntime]);

  return {
    inspectorModalOpen,
    createModalOpen,
    createModalContext,
    openInspector,
    closeInspector,
    openCreateModalForParent,
    openCreateGoalModal,
    closeCreateModal,
  };
}
