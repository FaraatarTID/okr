import type { Dispatch, SetStateAction } from "react";

import type { ReadQueryUser } from "@/lib/api";
import { passwordLimitMessage } from "@/lib/password-limit";
import type { AdminResetDraft } from "./adminTypes";

type AdminUsersListProps = {
  adminUsers: ReadQueryUser[];
  userLabelById: Map<number, string>;
  teamLabelById: Map<number, string>;
  isAdmin: boolean;
  adminResetDraft: AdminResetDraft;
  setAdminResetDraft: Dispatch<SetStateAction<AdminResetDraft>>;
  onAdminToggleUserActive: (user: ReadQueryUser) => void;
  onAdminResetPassword: () => void;
};

export default function AdminUsersList({
  adminUsers,
  userLabelById,
  teamLabelById,
  isAdmin,
  adminResetDraft,
  setAdminResetDraft,
  onAdminToggleUserActive,
  onAdminResetPassword,
}: AdminUsersListProps) {
  return (
    <div className="atlas-node-list" style={{ maxHeight: "52vh" }}>
      {adminUsers.length ? (
        adminUsers.map((row) => (
          <div key={row.id} style={{ border: "1px solid var(--line)", borderRadius: 10, background: "var(--surface-alt)", padding: "0.58rem 0.62rem", marginBottom: "0.45rem" }}>
            <div style={{ display: "flex", justifyContent: "space-between", gap: "0.5rem", flexWrap: "wrap" }}>
              <div>
                <strong>{row.display_name || row.username}</strong>
                <div style={{ fontSize: "0.82rem", color: "var(--ink-soft)" }}>
                  Username: {row.username} | Role: {row.role}
                </div>
                <div style={{ fontSize: "0.8rem", color: "var(--ink-soft)", marginTop: "0.1rem" }}>
                  Manager: {row.manager_id ? (userLabelById.get(row.manager_id) || "Unknown") : "None"} | Team:{" "}
                  {row.team_id ? (teamLabelById.get(row.team_id) || "Unknown") : "None"}
                </div>
              </div>
              <div style={{ fontSize: "0.82rem", color: row.is_active ? "var(--accent)" : "var(--ink-soft)" }}>
                {row.is_active ? "Active" : "Inactive"}
              </div>
            </div>
            <div style={{ display: "flex", gap: "0.45rem", marginTop: "0.48rem", flexWrap: "wrap" }}>
              <button className="primary-button" type="button" onClick={() => onAdminToggleUserActive(row)}>
                {row.is_active ? "Deactivate" : "Activate"}
              </button>
              {isAdmin ? (
                <button
                  className="primary-button"
                  type="button"
                  onClick={() => {
                    setAdminResetDraft((prev) => ({
                      ...prev,
                      userId: prev.userId === String(row.id) ? "" : String(row.id),
                      newPassword: "",
                    }));
                  }}
                >
                  {adminResetDraft.userId === String(row.id) ? "Cancel password change" : "Change password"}
                </button>
              ) : null}
            </div>
            {isAdmin && adminResetDraft.userId === String(row.id) ? (
              <div style={{ marginTop: "0.55rem", paddingTop: "0.55rem", borderTop: "1px solid var(--line)" }}>
                <p style={{ margin: 0, color: "var(--ink-soft)", fontSize: "0.82rem" }}>
                  At least 12 characters with uppercase, lowercase, number, and symbol.
                </p>
                <input
                  className="input"
                  type="password"
                  value={adminResetDraft.newPassword}
                  onChange={(event) => setAdminResetDraft((prev) => ({ ...prev, newPassword: event.target.value }))}
                  placeholder="New password"
                  autoComplete="new-password"
                  style={{ marginTop: "0.4rem" }}
                />
                {passwordLimitMessage(adminResetDraft.newPassword) ? (
                  <p style={{ margin: "0.3rem 0 0", color: "var(--danger, #b3261e)", fontSize: "0.82rem" }}>
                    {passwordLimitMessage(adminResetDraft.newPassword)}
                  </p>
                ) : null}
                <label style={{ marginTop: "0.4rem", display: "flex", alignItems: "center", gap: "0.4rem", fontSize: "0.86rem" }}>
                  <input
                    type="checkbox"
                    checked={adminResetDraft.requireChange}
                    onChange={(event) => setAdminResetDraft((prev) => ({ ...prev, requireChange: event.target.checked }))}
                  />
                  Require change at next login
                </label>
                <button className="primary-button" type="button" onClick={onAdminResetPassword} style={{ marginTop: "0.5rem" }}>
                  Reset password
                </button>
              </div>
            ) : null}
          </div>
        ))
      ) : (
        <p style={{ margin: 0, color: "var(--ink-soft)" }}>No users found.</p>
      )}
    </div>
  );
}
