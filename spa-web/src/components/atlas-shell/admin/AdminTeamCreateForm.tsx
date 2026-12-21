import type { Dispatch, SetStateAction } from "react";

import type { AdminTeamDraft } from "./adminTypes";

type AdminTeamCreateFormProps = {
  adminTeamDraft: AdminTeamDraft;
  setAdminTeamDraft: Dispatch<SetStateAction<AdminTeamDraft>>;
  onAdminCreateTeam: () => void;
};

export default function AdminTeamCreateForm({
  adminTeamDraft,
  setAdminTeamDraft,
  onAdminCreateTeam,
}: AdminTeamCreateFormProps) {
  return (
    <>
      <p className="kicker" style={{ margin: 0 }}>
        Create team
      </p>
      <div className="grid-2" style={{ marginTop: "0.45rem", gap: "0.5rem" }}>
        <input
          className="input"
          value={adminTeamDraft.name}
          onChange={(event) => setAdminTeamDraft((prev) => ({ ...prev, name: event.target.value }))}
          placeholder="Team name"
        />
        <input
          className="input"
          value={adminTeamDraft.description}
          onChange={(event) => setAdminTeamDraft((prev) => ({ ...prev, description: event.target.value }))}
          placeholder="Description (optional)"
        />
      </div>
      <button className="primary-button" type="button" onClick={onAdminCreateTeam} style={{ marginTop: "0.5rem" }}>
        Create team
      </button>
    </>
  );
}
