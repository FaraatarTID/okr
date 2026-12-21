import type { Dispatch, SetStateAction } from "react";

import type { ReadQueryTeam } from "@/lib/api";

type AdminTeamsListProps = {
  adminTeams: ReadQueryTeam[];
  setAdminTeams: Dispatch<SetStateAction<ReadQueryTeam[]>>;
  onAdminUpdateTeam: (team: ReadQueryTeam) => void;
  onAdminDeleteTeam: (team: ReadQueryTeam) => void;
};

export default function AdminTeamsList({
  adminTeams,
  setAdminTeams,
  onAdminUpdateTeam,
  onAdminDeleteTeam,
}: AdminTeamsListProps) {
  return (
    <div className="atlas-node-list" style={{ maxHeight: "52vh" }}>
      {adminTeams.length ? (
        adminTeams.map((team) => (
          <div key={team.id} style={{ border: "1px solid var(--line)", borderRadius: 10, background: "var(--surface-alt)", padding: "0.58rem 0.62rem", marginBottom: "0.45rem" }}>
            <input
              className="input"
              value={team.name}
              onChange={(event) =>
                setAdminTeams((prev) =>
                  prev.map((item) => (item.id === team.id ? { ...item, name: event.target.value } : item)),
                )
              }
            />
            <input
              className="input"
              value={String(team.description || "")}
              onChange={(event) =>
                setAdminTeams((prev) =>
                  prev.map((item) =>
                    item.id === team.id ? { ...item, description: event.target.value } : item,
                  ),
                )
              }
              style={{ marginTop: "0.35rem" }}
            />
            <div style={{ display: "flex", gap: "0.45rem", marginTop: "0.48rem", flexWrap: "wrap" }}>
              <button className="primary-button" type="button" onClick={() => onAdminUpdateTeam(team)}>
                Update
              </button>
              <button className="primary-button" type="button" onClick={() => onAdminDeleteTeam(team)}>
                Delete
              </button>
            </div>
          </div>
        ))
      ) : (
        <p style={{ margin: 0, color: "var(--ink-soft)" }}>No teams found.</p>
      )}
    </div>
  );
}
