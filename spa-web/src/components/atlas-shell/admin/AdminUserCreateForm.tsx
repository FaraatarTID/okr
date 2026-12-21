import type { Dispatch, SetStateAction } from "react";

import type { ReadQueryTeam, ReadQueryUser } from "@/lib/api";
import { passwordLimitMessage } from "@/lib/password-limit";
import type { AdminUserDraft } from "./adminTypes";

type AdminUserCreateFormProps = {
  adminUserDraft: AdminUserDraft;
  setAdminUserDraft: Dispatch<SetStateAction<AdminUserDraft>>;
  onAdminCreateUser: () => void;
  managerOptions: ReadQueryUser[];
  adminTeams: ReadQueryTeam[];
};

export default function AdminUserCreateForm({
  adminUserDraft,
  setAdminUserDraft,
  onAdminCreateUser,
  managerOptions,
  adminTeams,
}: AdminUserCreateFormProps) {
  return (
    <>
      <p className="kicker" style={{ margin: 0 }}>
        Create user
      </p>
      <div className="grid-2" style={{ marginTop: "0.45rem", gap: "0.5rem" }}>
        <input
          className="input"
          value={adminUserDraft.username}
          onChange={(event) => setAdminUserDraft((prev) => ({ ...prev, username: event.target.value }))}
          placeholder="Username"
        />
        <input
          className="input"
          value={adminUserDraft.displayName}
          onChange={(event) => setAdminUserDraft((prev) => ({ ...prev, displayName: event.target.value }))}
          placeholder="Display name"
        />
        <input
          className="input"
          type="password"
          value={adminUserDraft.password}
          onChange={(event) => setAdminUserDraft((prev) => ({ ...prev, password: event.target.value }))}
          placeholder="Password"
        />
        {passwordLimitMessage(adminUserDraft.password) ? (
          <p style={{ margin: "0.3rem 0 0", color: "var(--danger, #b3261e)", fontSize: "0.82rem" }}>
            {passwordLimitMessage(adminUserDraft.password)}
          </p>
        ) : null}
        <select
          className="input"
          value={adminUserDraft.role}
          onChange={(event) =>
            setAdminUserDraft((prev) => ({
              ...prev,
              role: event.target.value as "admin" | "manager" | "member",
            }))
          }
        >
          <option value="member">member</option>
          <option value="manager">manager</option>
          <option value="admin">admin</option>
        </select>
        <select
          className="input"
          value={adminUserDraft.managerId}
          onChange={(event) => setAdminUserDraft((prev) => ({ ...prev, managerId: event.target.value }))}
          disabled={adminUserDraft.role !== "member"}
        >
          <option value="">
            {adminUserDraft.role === "member" ? "Select manager" : "Manager not required"}
          </option>
          {managerOptions.map((row) => (
            <option key={`user-manager-${row.id}`} value={String(row.id)}>
              {String(row.display_name || row.username || "").trim() || row.username}
            </option>
          ))}
        </select>
        <select
          className="input"
          value={adminUserDraft.teamId}
          onChange={(event) => setAdminUserDraft((prev) => ({ ...prev, teamId: event.target.value }))}
        >
          <option value="">Select team (optional)</option>
          {adminTeams
            .slice()
            .sort((a, b) => String(a.name || "").localeCompare(String(b.name || "")))
            .map((row) => (
              <option key={`user-team-${row.id}`} value={String(row.id)}>
                {String(row.name || "").trim() || `Team ${row.id}`}
              </option>
            ))}
        </select>
      </div>
      <label style={{ marginTop: "0.4rem", display: "flex", alignItems: "center", gap: "0.4rem", fontSize: "0.86rem" }}>
        <input
          type="checkbox"
          checked={adminUserDraft.mustChangePassword}
          onChange={(event) =>
            setAdminUserDraft((prev) => ({ ...prev, mustChangePassword: event.target.checked }))
          }
        />
        Require password change at first login
      </label>
      <button className="primary-button" type="button" onClick={onAdminCreateUser} style={{ marginTop: "0.5rem" }}>
        Create user
      </button>
    </>
  );
}
