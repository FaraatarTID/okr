import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import AtlasTimerModal from "@/components/atlas-shell/AtlasTimerModal";
import type { AuthUser } from "@/lib/api";
import type { AtlasIndexNode } from "@/lib/atlas";

const user: AuthUser = {
  id: 1,
  username: "alice",
  display_name: "Alice",
  role: "member",
};

const focusTask = {
  id: 4,
  title: "Initiative Alpha",
} as AtlasIndexNode;

describe("AtlasTimerModal", () => {
  it("shows the active task, elapsed time, errors, and messages", () => {
    render(
      <AtlasTimerModal
        focusTaskMeta={focusTask}
        user={user}
        activeTimerStartedAt="2026-03-02T09:00:00"
        activeTimerElapsedSeconds={3725}
        timerSummary="Progress notes"
        setTimerSummary={vi.fn()}
        timerPending={false}
        timerError="Timer error"
        timerMessage="Timer saved"
        handleTimerStop={vi.fn()}
        onClose={vi.fn()}
      />,
    );

    expect(screen.getByRole("heading", { name: "Initiative Alpha" })).toBeTruthy();
    expect(screen.getByText(/01:02:05/)).toBeTruthy();
    expect(screen.getByText("Timer error")).toBeTruthy();
    expect(screen.getByText("Timer saved")).toBeTruthy();
    expect(screen.getByDisplayValue("Progress notes")).toBeTruthy();
  });

  it("wires summary edits and modal actions", () => {
    const setTimerSummary = vi.fn();
    const handleTimerStop = vi.fn();
    const onClose = vi.fn();

    render(
      <AtlasTimerModal
        focusTaskMeta={null}
        user={user}
        activeTimerStartedAt=""
        activeTimerElapsedSeconds={0}
        timerSummary=""
        setTimerSummary={setTimerSummary}
        timerPending={false}
        timerError=""
        timerMessage=""
        handleTimerStop={handleTimerStop}
        onClose={onClose}
      />,
    );

    expect(screen.getByText("Active initiative")).toBeTruthy();
    fireEvent.change(screen.getByLabelText("Session summary"), {
      target: { value: "Updated summary" },
    });
    expect(setTimerSummary).toHaveBeenCalledWith("Updated summary");

    fireEvent.click(screen.getByRole("button", { name: /Stop timer \+ save log/ }));
    expect(handleTimerStop).toHaveBeenCalledTimes(1);

    fireEvent.click(screen.getByRole("button", { name: "Close" }));
    fireEvent.click(screen.getByRole("button", { name: "Hide" }));
    expect(onClose).toHaveBeenCalledTimes(2);
  });

  it("disables stop while pending", () => {
    render(
      <AtlasTimerModal
        focusTaskMeta={focusTask}
        user={user}
        activeTimerStartedAt=""
        activeTimerElapsedSeconds={0}
        timerSummary=""
        setTimerSummary={vi.fn()}
        timerPending
        timerError=""
        timerMessage=""
        handleTimerStop={vi.fn()}
        onClose={vi.fn()}
      />,
    );

    const stopButton = screen.getByRole("button", { name: "Saving..." });
    expect((stopButton as HTMLButtonElement).disabled).toBe(true);
  });
});
