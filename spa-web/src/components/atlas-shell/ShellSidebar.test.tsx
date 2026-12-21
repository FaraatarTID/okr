import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import ShellSidebar from "@/components/atlas-shell/ShellSidebar";
import type { AuthUser } from "@/lib/api";
import type { AtlasIndexNode } from "@/lib/atlas";
import type { AtlasRuntime } from "@/components/atlas-shell/useAtlasViewData";

const user: AuthUser = {
  id: 1,
  username: "alice",
  display_name: "Alice",
  role: "member",
};

const focusTask = {
  id: 4,
  title: "Task Four",
} as AtlasIndexNode;

const atlasRuntime = {
  roots: ["initiative_4"],
  index: {
    initiative_4: { id: 4, title: "Task Four", type: "INITIATIVE" },
  },
} as unknown as AtlasRuntime;

function baseProps() {
  return {
    user,
    isAdmin: false,
    mode: "atlas",
    sidebarItems: [
      { id: "atlas", label: "Atlas", mode: "atlas" },
      { id: "dashboard", label: "Dashboard", mode: "dashboard" },
    ],
    onSelectMode: vi.fn(),
    onSignOut: vi.fn(),
    taskRefs: ["initiative_4"],
    atlasRuntime,
    focusTaskRef: "initiative_4",
    onFocusTaskRefChange: vi.fn(),
    focusTaskMeta: focusTask,
    focusTaskRunning: false,
    onOpenTimerModal: vi.fn(),
    onStartTimer: vi.fn(),
    timerPending: false,
    timerError: "",
    timerMessage: "",
    aiSuggestPending: false,
    aiSuggestion: null,
    onSuggestNextTask: vi.fn(),
  };
}

describe("ShellSidebar", () => {
  it("renders focus task options, navigation, and timer and suggestion actions", () => {
    const props = baseProps();
    render(<ShellSidebar {...props} />);

    expect(screen.getByText(/Target: Task Four \(#4\)/)).toBeTruthy();
    expect(screen.getByText("Timer status: Stopped")).toBeTruthy();
    expect(screen.getByRole("option", { name: "Task Four (initiative_4)" })).toBeTruthy();

    fireEvent.change(screen.getByLabelText("Active Initiative"), {
      target: { value: "initiative_4" },
    });
    expect(props.onFocusTaskRefChange).toHaveBeenCalledWith("initiative_4");

    fireEvent.click(screen.getByRole("button", { name: "Start timer" }));
    expect(props.onStartTimer).toHaveBeenCalledTimes(1);

    fireEvent.click(screen.getByRole("button", { name: "Suggest Next Initiative" }));
    expect(props.onSuggestNextTask).toHaveBeenCalledTimes(1);

    fireEvent.click(screen.getByRole("button", { name: "Dashboard" }));
    expect(props.onSelectMode).toHaveBeenCalledWith("dashboard");
  });

  it("opens the timer modal while running and renders an AI suggestion", () => {
    const props = {
      ...baseProps(),
      focusTaskRunning: true,
      aiSuggestion: {
        taskRef: "initiative_4",
        reason: "Next best step",
        confidence: 82,
      },
    };
    render(<ShellSidebar {...props} />);

    expect(screen.getByText("Timer status: Running")).toBeTruthy();
    expect(screen.getByText(/Suggested: initiative_4 \(82%\)/)).toBeTruthy();

    fireEvent.click(screen.getByRole("button", { name: "Open timer modal" }));
    expect(props.onOpenTimerModal).toHaveBeenCalledTimes(1);
  });

  it("disables suggestion when no initiatives exist", () => {
    const props = { ...baseProps(), taskRefs: [] };
    render(<ShellSidebar {...props} />);

    const suggestButton = screen.getByRole("button", { name: "Suggest Next Initiative" });
    expect((suggestButton as HTMLButtonElement).disabled).toBe(true);
  });
});
