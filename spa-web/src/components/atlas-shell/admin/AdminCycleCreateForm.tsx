import type { Dispatch, SetStateAction } from "react";

import type { ReadQueryUser } from "@/lib/api";
import type { AdminCreateCycleDraft } from "./adminTypes";

type AdminCycleCreateFormProps = {
  isAdmin: boolean;
  adminCreateCycleDraft: AdminCreateCycleDraft;
  setAdminCreateCycleDraft: Dispatch<SetStateAction<AdminCreateCycleDraft>>;
  onAdminCreateCycle: () => void;
  managerOptions: ReadQueryUser[];
};

export default function AdminCycleCreateForm({
  isAdmin,
  adminCreateCycleDraft,
  setAdminCreateCycleDraft,
  onAdminCreateCycle,
  managerOptions,
}: AdminCycleCreateFormProps) {
  return (
    <>
      <p className="kicker" style={{ margin: 0 }}>
        Create cycle
      </p>
      <div className="grid-2" style={{ marginTop: "0.45rem", gap: "0.5rem" }}>
        <input
          className="input"
          value={adminCreateCycleDraft.title}
          onChange={(event) =>
            setAdminCreateCycleDraft((prev) => ({ ...prev, title: event.target.value }))
          }
          placeholder="Cycle title (example: Q1-2026)"
        />
        <label style={{ display: "flex", alignItems: "center", gap: "0.4rem", fontSize: "0.86rem" }}>
          <input
            type="checkbox"
            checked={adminCreateCycleDraft.isActive}
            onChange={(event) =>
              setAdminCreateCycleDraft((prev) => ({ ...prev, isActive: event.target.checked }))
            }
          />
          Active cycle
        </label>
        <input
          type="date"
          className="input"
          value={adminCreateCycleDraft.startDate}
          onChange={(event) =>
            setAdminCreateCycleDraft((prev) => ({ ...prev, startDate: event.target.value }))
          }
        />
        <input
          type="date"
          className="input"
          value={adminCreateCycleDraft.endDate}
          onChange={(event) =>
            setAdminCreateCycleDraft((prev) => ({ ...prev, endDate: event.target.value }))
          }
        />
        <select
          className="input"
          value={adminCreateCycleDraft.ownerManagerId}
          onChange={(event) =>
            setAdminCreateCycleDraft((prev) => ({ ...prev, ownerManagerId: event.target.value }))
          }
          disabled={!isAdmin}
          title={isAdmin ? undefined : "Cycles created by managers are anchored on the manager."}
        >
          <option value="">
            {isAdmin
              ? "Select cycle owner (manager/admin)"
              : "You will be set as the cycle owner"}
          </option>
          {managerOptions.map((row) => (
            <option key={`cycle-owner-${row.id}`} value={String(row.id)}>
              {String(row.display_name || row.username || "").trim() || row.username}
            </option>
          ))}
        </select>
      </div>
      <button
        className="primary-button"
        type="button"
        onClick={onAdminCreateCycle}
        style={{ marginTop: "0.5rem" }}
      >
        Create cycle
      </button>
    </>
  );
}
