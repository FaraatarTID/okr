import { act, renderHook } from "@testing-library/react";
import * as React from "react";
import { describe, expect, it } from "vitest";

import type { NodeCreateDraft } from "@/components/atlas-shell/useInspectorNodeActions";
import useShellModals from "@/components/atlas-shell/useShellModals";
import type { AtlasRuntime } from "@/components/atlas-shell/useAtlasViewData";

const runtime = {
  roots: ["goal_1"],
  index: {
    goal_1: { id: 1, type: "GOAL" },
    objective_2: { id: 2, type: "OBJECTIVE" },
    key_result_3: { id: 3, type: "KEY_RESULT" },
    initiative_4: { id: 4, type: "INITIATIVE" },
  },
} as unknown as AtlasRuntime;

const baseDraft: NodeCreateDraft = {
  createType: "goal",
  title: "",
  description: "",
  cycleId: "7",
  tags: "",
  targetValue: "",
  unit: "",
  estimatedMinutes: "",
  deadline: "",
};

function renderModals(atlasRuntime: AtlasRuntime | null = runtime) {
  return renderHook(() => {
    const [selectedRef, setSelectedRef] = React.useState("");
    const [createDraft, setCreateDraft] = React.useState<NodeCreateDraft>(baseDraft);
    const modals = useShellModals({
      atlasRuntime,
      setSelectedRef,
      setCreateDraft,
    });
    return { selectedRef, createDraft, ...modals };
  });
}

describe("useShellModals", () => {
  it("opens the inspector with the selected ref and closes it", () => {
    const { result } = renderModals();

    act(() => result.current.openInspector("initiative_4"));
    expect(result.current.inspectorModalOpen).toBe(true);
    expect(result.current.selectedRef).toBe("initiative_4");

    act(() => result.current.closeInspector());
    expect(result.current.inspectorModalOpen).toBe(false);
  });

  it("opens the create modal for a goal with a goal draft and empty context", () => {
    const { result } = renderModals();

    act(() => result.current.openCreateGoalModal());

    expect(result.current.createModalOpen).toBe(true);
    expect(result.current.createDraft.createType).toBe("goal");
    expect(result.current.createModalContext).toEqual({
      goalId: null,
      objectiveId: null,
      keyResultId: null,
    });
  });

  it("derives create type and context from each parent type", () => {
    const { result } = renderModals();

    act(() => result.current.openCreateModalForParent("goal_1"));
    expect(result.current.createDraft.createType).toBe("objective");
    expect(result.current.createModalContext).toEqual({
      goalId: 1,
      objectiveId: null,
      keyResultId: null,
    });

    act(() => result.current.openCreateModalForParent("objective_2"));
    expect(result.current.createDraft.createType).toBe("key_result");
    expect(result.current.createModalContext).toEqual({
      goalId: null,
      objectiveId: 2,
      keyResultId: null,
    });

    act(() => result.current.openCreateModalForParent("key_result_3"));
    expect(result.current.createDraft.createType).toBe("initiative");
    expect(result.current.createModalContext).toEqual({
      goalId: null,
      objectiveId: null,
      keyResultId: 3,
    });

    act(() => result.current.openCreateModalForParent("initiative_4"));
    expect(result.current.createDraft.createType).toBe("initiative");
    expect(result.current.createModalContext).toEqual({
      goalId: null,
      objectiveId: null,
      keyResultId: null,
    });
  });

  it("keeps the draft type and empty context for an unknown parent", () => {
    const { result } = renderModals();

    act(() => result.current.openCreateModalForParent("goal_999"));

    expect(result.current.createModalOpen).toBe(true);
    expect(result.current.createDraft.createType).toBe("goal");
    expect(result.current.createModalContext).toEqual({
      goalId: null,
      objectiveId: null,
      keyResultId: null,
    });

    act(() => result.current.closeCreateModal());
    expect(result.current.createModalOpen).toBe(false);
  });

  it("returns empty create context when no runtime is available", () => {
    const { result } = renderModals(null);

    act(() => result.current.openCreateModalForParent("goal_1"));

    expect(result.current.createDraft.createType).toBe("goal");
    expect(result.current.createModalContext).toEqual({
      goalId: null,
      objectiveId: null,
      keyResultId: null,
    });
  });
});
