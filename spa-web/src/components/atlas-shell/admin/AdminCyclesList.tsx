import type { Dispatch, SetStateAction } from "react";

import type { CycleSummary, ReadQueryUser } from "@/lib/api";

type AdminCyclesListProps = {
  adminCycles: CycleSummary[];
  cycleOwnerDraftById: Record<number, string>;
  setCycleOwnerDraftById: Dispatch<SetStateAction<Record<number, string>>>;
  managerOptions: ReadQueryUser[];
  userLabelById: Map<number, string>;
  onAdminUpdateCycleOwner: (cycle: CycleSummary, ownerManagerId: number | null) => void;
  onAdminSetCycleActive: (cycle: CycleSummary, isActive: boolean) => void;
  onAdminDeleteCycle: (cycle: CycleSummary) => void;
  cyclePeriodLabel: (cycle: Pick<CycleSummary, "start_date" | "end_date"> | null) => string;
  toDateInputValue: (value: unknown) => string;
};

export default function AdminCyclesList({
  adminCycles,
  cycleOwnerDraftById,
  setCycleOwnerDraftById,
  managerOptions,
  userLabelById,
  onAdminUpdateCycleOwner,
  onAdminSetCycleActive,
  onAdminDeleteCycle,
  cyclePeriodLabel,
  toDateInputValue,
}: AdminCyclesListProps) {
  return (
    <div className="atlas-node-list" style={{ maxHeight: "52vh" }}>
      {adminCycles.length ? (
        adminCycles.map((cycle) => (
          <div
            key={cycle.id}
            style={{
              border: "1px solid var(--line)",
              borderRadius: 10,
              background: "var(--surface-alt)",
              padding: "0.58rem 0.62rem",
              marginBottom: "0.45rem",
            }}
          >
            <div style={{ display: "flex", justifyContent: "space-between", gap: "0.5rem", flexWrap: "wrap" }}>
              <div>
                <strong>{cycle.title}</strong>
                <div style={{ fontSize: "0.82rem", color: "var(--ink-soft)", marginTop: "0.1rem" }}>
                  {cyclePeriodLabel(cycle) || `${toDateInputValue(cycle.start_date)} to ${toDateInputValue(cycle.end_date)}`}
                </div>
                <div style={{ fontSize: "0.8rem", color: "var(--ink-soft)", marginTop: "0.1rem" }}>
                  Owner: {cycle.owner_manager_id ? (userLabelById.get(cycle.owner_manager_id) || "Unknown manager") : "Unassigned"}
                </div>
              </div>
              <div style={{ fontSize: "0.82rem", color: cycle.is_active ? "var(--accent)" : "var(--ink-soft)" }}>
                {cycle.is_active ? "Active" : "Inactive"}
              </div>
            </div>
            <div style={{ display: "flex", gap: "0.45rem", marginTop: "0.48rem", flexWrap: "wrap" }}>
              <select
                className="input"
                value={cycleOwnerDraftById[cycle.id] ?? String(cycle.owner_manager_id || "")}
                onChange={(event) =>
                  setCycleOwnerDraftById((prev) => ({ ...prev, [cycle.id]: event.target.value }))
                }
                style={{ minWidth: 220 }}
              >
                <option value="">Select owner</option>
                {managerOptions.map((row) => (
                  <option key={`cycle-owner-row-${cycle.id}-${row.id}`} value={String(row.id)}>
                    {String(row.display_name || row.username || "").trim() || row.username}
                  </option>
                ))}
              </select>
              <button
                className="primary-button"
                type="button"
                onClick={() => {
                  const raw = cycleOwnerDraftById[cycle.id] ?? String(cycle.owner_manager_id || "");
                  const parsed = Number.parseInt(raw, 10);
                  onAdminUpdateCycleOwner(cycle, Number.isFinite(parsed) && parsed > 0 ? parsed : null);
                }}
              >
                Save owner
              </button>
              <button
                className="primary-button"
                type="button"
                onClick={() => onAdminSetCycleActive(cycle, !cycle.is_active)}
              >
                {cycle.is_active ? "Deactivate" : "Activate"}
              </button>
              <button className="primary-button" type="button" onClick={() => onAdminDeleteCycle(cycle)}>
                Delete
              </button>
            </div>
          </div>
        ))
      ) : (
        <p style={{ margin: 0, color: "var(--ink-soft)" }}>No cycles found.</p>
      )}
    </div>
  );
}
