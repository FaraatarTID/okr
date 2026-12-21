"use client";

import { useEffect, useMemo, useState, type Dispatch, type SetStateAction } from "react";

import type {
  AdminAiHealthResponse,
  AdminDbRestoreResponse,
  AdminPdfHealthResponse,
  AuditSummaryView,
  CycleSummary,
  ReadQueryTeam,
  ReadQueryUser,
} from "@/lib/api";

import AdminAiHealthPanel from "@/components/atlas-shell/admin/AdminAiHealthPanel";
import AdminAuditPanel from "@/components/atlas-shell/admin/AdminAuditPanel";
import AdminBackupPanel from "@/components/atlas-shell/admin/AdminBackupPanel";
import AdminCycleCreateForm from "@/components/atlas-shell/admin/AdminCycleCreateForm";
import AdminCyclesList from "@/components/atlas-shell/admin/AdminCyclesList";
import AdminTeamCreateForm from "@/components/atlas-shell/admin/AdminTeamCreateForm";
import AdminTeamsList from "@/components/atlas-shell/admin/AdminTeamsList";
import AdminUserCreateForm from "@/components/atlas-shell/admin/AdminUserCreateForm";
import AdminUsersList from "@/components/atlas-shell/admin/AdminUsersList";
import type {
  AdminCreateCycleDraft,
  AdminResetDraft,
  AdminTab,
  AdminTeamDraft,
  AdminUserDraft,
} from "@/components/atlas-shell/admin/adminTypes";

export type {
  AdminCreateCycleDraft,
  AdminResetDraft,
  AdminTab,
  AdminTeamDraft,
  AdminUserDraft,
} from "@/components/atlas-shell/admin/adminTypes";

const ADMIN_TABS: ReadonlyArray<{ id: AdminTab; label: string }> = [
  { id: "cycles", label: "Cycles" },
  { id: "users", label: "Users" },
  { id: "teams", label: "Teams" },
  { id: "backup", label: "Backup" },
  { id: "audit", label: "Audit" },
  { id: "ai", label: "AI/PDF Health" },
];

type AdminModePanelProps = {
  isAdmin: boolean;
  isManager: boolean;
  adminTab: AdminTab;
  setAdminTab: (value: AdminTab) => void;
  adminCreateCycleDraft: AdminCreateCycleDraft;
  setAdminCreateCycleDraft: Dispatch<SetStateAction<AdminCreateCycleDraft>>;
  onAdminCreateCycle: () => void;
  adminUserDraft: AdminUserDraft;
  setAdminUserDraft: Dispatch<SetStateAction<AdminUserDraft>>;
  onAdminCreateUser: () => void;
  adminTeamDraft: AdminTeamDraft;
  setAdminTeamDraft: Dispatch<SetStateAction<AdminTeamDraft>>;
  onAdminCreateTeam: () => void;
  adminResetDraft: AdminResetDraft;
  setAdminResetDraft: Dispatch<SetStateAction<AdminResetDraft>>;
  onAdminResetPassword: () => void;
  adminBackupPending: boolean;
  onAdminBackupExport: () => void;
  setAdminBackupFile: Dispatch<SetStateAction<File | null>>;
  setAdminBackupRestoreResult: Dispatch<SetStateAction<AdminDbRestoreResponse | null>>;
  adminBackupConfirm: string;
  setAdminBackupConfirm: Dispatch<SetStateAction<string>>;
  onAdminBackupRestore: () => void;
  adminBackupRestoreResult: AdminDbRestoreResponse | null;
  formatOptionalDate: (value: unknown) => string;
  adminHealthPending: boolean;
  onLoadAdminHealthConfig: () => void;
  onLoadAdminHealthLive: () => void;
  adminAuditSummary: AuditSummaryView | null;
  adminAuditSummaryPending: boolean;
  adminAuditSummaryError: string;
  onLoadAdminAuditSummary: () => void;
  adminAiHealth: AdminAiHealthResponse | null;
  adminPdfHealth: AdminPdfHealthResponse | null;
  adminCyclesPending: boolean;
  adminDataPending: boolean;
  adminCycleError: string;
  adminDataError: string;
  adminCycleMessage: string;
  setAdminCycleMessage: Dispatch<SetStateAction<string>>;
  adminCycles: CycleSummary[];
  onAdminSetCycleActive: (cycle: CycleSummary, isActive: boolean) => void;
  onAdminUpdateCycleOwner: (cycle: CycleSummary, ownerManagerId: number | null) => void;
  onAdminDeleteCycle: (cycle: CycleSummary) => void;
  cyclePeriodLabel: (cycle: Pick<CycleSummary, "start_date" | "end_date"> | null) => string;
  toDateInputValue: (value: unknown) => string;
  adminUsers: ReadQueryUser[];
  onAdminToggleUserActive: (user: ReadQueryUser) => void;
  adminTeams: ReadQueryTeam[];
  setAdminTeams: Dispatch<SetStateAction<ReadQueryTeam[]>>;
  onAdminUpdateTeam: (team: ReadQueryTeam) => void;
  onAdminDeleteTeam: (team: ReadQueryTeam) => void;
};

export default function AdminModePanel({
  isAdmin,
  isManager,
  adminTab,
  setAdminTab,
  adminCreateCycleDraft,
  setAdminCreateCycleDraft,
  onAdminCreateCycle,
  adminUserDraft,
  setAdminUserDraft,
  onAdminCreateUser,
  adminTeamDraft,
  setAdminTeamDraft,
  onAdminCreateTeam,
  adminResetDraft,
  setAdminResetDraft,
  onAdminResetPassword,
  adminBackupPending,
  onAdminBackupExport,
  setAdminBackupFile,
  setAdminBackupRestoreResult,
  adminBackupConfirm,
  setAdminBackupConfirm,
  onAdminBackupRestore,
  adminBackupRestoreResult,
  formatOptionalDate,
  adminHealthPending,
  onLoadAdminHealthConfig,
  onLoadAdminHealthLive,
  adminAuditSummary,
  adminAuditSummaryPending,
  adminAuditSummaryError,
  onLoadAdminAuditSummary,
  adminAiHealth,
  adminPdfHealth,
  adminCyclesPending,
  adminDataPending,
  adminCycleError,
  adminDataError,
  adminCycleMessage,
  setAdminCycleMessage,
  adminCycles,
  onAdminSetCycleActive,
  onAdminUpdateCycleOwner,
  onAdminDeleteCycle,
  cyclePeriodLabel,
  toDateInputValue,
  adminUsers,
  onAdminToggleUserActive,
  adminTeams,
  setAdminTeams,
  onAdminUpdateTeam,
  onAdminDeleteTeam,
}: AdminModePanelProps) {
  const [cycleOwnerDraftById, setCycleOwnerDraftById] = useState<Record<number, string>>({});

  // Status/error banners belong to the tab that produced them. Clear them when
  // the admin switches tabs so e.g. "Cycle activated." does not linger on the
  // Users/Teams/Backup tabs.
  useEffect(() => {
    setAdminCycleMessage("");
  }, [adminTab, setAdminCycleMessage]);

  const managerOptions = useMemo(
    () =>
      adminUsers
        .filter((row) => row.is_active && (row.role === "manager" || row.role === "admin"))
        .sort((a, b) =>
          String(a.display_name || a.username || "")
            .toLowerCase()
            .localeCompare(String(b.display_name || b.username || "").toLowerCase()),
        ),
    [adminUsers],
  );
  const userLabelById = useMemo(() => {
    const map = new Map<number, string>();
    for (const row of adminUsers) {
      map.set(row.id, String(row.display_name || row.username || "").trim() || row.username);
    }
    return map;
  }, [adminUsers]);
  const teamLabelById = useMemo(() => {
    const map = new Map<number, string>();
    for (const row of adminTeams) {
      map.set(row.id, String(row.name || "").trim() || `Team ${row.id}`);
    }
    return map;
  }, [adminTeams]);

  return (
    <section className="panel" style={{ marginTop: "0.9rem", padding: "0.9rem" }}>
      <p className="kicker">{isAdmin ? "Admin" : "Cycle Management"}</p>
      <h2 style={{ margin: "0.1rem 0 0.45rem", fontSize: "1.05rem" }}>
        {isAdmin ? "Platform Controls" : "Cycles"}
      </h2>
      {!isAdmin && !isManager ? (
        <p style={{ margin: 0, color: "var(--error)", fontSize: "0.86rem" }}>
          Admin or manager role required.
        </p>
      ) : (
        <>
          {isAdmin ? (
            <div style={{ display: "flex", gap: "0.45rem", flexWrap: "wrap", marginBottom: "0.6rem" }}>
              {(ADMIN_TABS as Array<{ id: AdminTab; label: string }>).map((tab) => {
                const isActive = adminTab === tab.id;
                return (
                  <button
                    key={tab.id}
                    className="primary-button"
                    type="button"
                    aria-pressed={isActive}
                    onClick={() => setAdminTab(tab.id)}
                    style={
                      isActive
                        ? { boxShadow: "0 0 0 2px var(--accent)", fontWeight: 700 }
                        : { opacity: 0.55 }
                    }
                  >
                    {tab.label}
                  </button>
                );
              })}
            </div>
          ) : null}
          <div
            style={{
              border: "1px solid var(--line)",
              borderRadius: 10,
              background: "var(--surface)",
              padding: "0.6rem",
              marginBottom: "0.8rem",
            }}
          >
            {adminTab === "cycles" ? (
              <AdminCycleCreateForm
                isAdmin={isAdmin}
                adminCreateCycleDraft={adminCreateCycleDraft}
                setAdminCreateCycleDraft={setAdminCreateCycleDraft}
                onAdminCreateCycle={onAdminCreateCycle}
                managerOptions={managerOptions}
              />
            ) : null}

            {adminTab === "users" ? (
              <AdminUserCreateForm
                adminUserDraft={adminUserDraft}
                setAdminUserDraft={setAdminUserDraft}
                onAdminCreateUser={onAdminCreateUser}
                managerOptions={managerOptions}
                adminTeams={adminTeams}
              />
            ) : null}

            {adminTab === "teams" ? (
              <AdminTeamCreateForm
                adminTeamDraft={adminTeamDraft}
                setAdminTeamDraft={setAdminTeamDraft}
                onAdminCreateTeam={onAdminCreateTeam}
              />
            ) : null}

            {adminTab === "backup" ? (
              <AdminBackupPanel
                adminBackupPending={adminBackupPending}
                onAdminBackupExport={onAdminBackupExport}
                setAdminBackupFile={setAdminBackupFile}
                setAdminBackupRestoreResult={setAdminBackupRestoreResult}
                adminBackupConfirm={adminBackupConfirm}
                setAdminBackupConfirm={setAdminBackupConfirm}
                onAdminBackupRestore={onAdminBackupRestore}
                adminBackupRestoreResult={adminBackupRestoreResult}
                formatOptionalDate={formatOptionalDate}
              />
            ) : null}

            {adminTab === "audit" ? (
              <AdminAuditPanel
                adminAuditSummary={adminAuditSummary}
                adminAuditSummaryPending={adminAuditSummaryPending}
                adminAuditSummaryError={adminAuditSummaryError}
                onLoadAdminAuditSummary={onLoadAdminAuditSummary}
                formatOptionalDate={formatOptionalDate}
              />
            ) : null}

            {adminTab === "ai" ? (
              <AdminAiHealthPanel
                adminHealthPending={adminHealthPending}
                onLoadAdminHealthConfig={onLoadAdminHealthConfig}
                onLoadAdminHealthLive={onLoadAdminHealthLive}
                adminAiHealth={adminAiHealth}
                adminPdfHealth={adminPdfHealth}
              />
            ) : null}
          </div>

          {adminCyclesPending || adminDataPending ? (
            <p style={{ margin: "0.3rem 0", color: "var(--ink-soft)" }}>Loading admin data...</p>
          ) : null}
          {adminCycleError ? <p style={{ margin: "0.3rem 0", color: "var(--error)" }}>{adminCycleError}</p> : null}
          {adminDataError ? <p style={{ margin: "0.3rem 0", color: "var(--error)" }}>{adminDataError}</p> : null}
          {adminCycleMessage ? <p style={{ margin: "0.3rem 0", color: "var(--accent)" }}>{adminCycleMessage}</p> : null}

          {adminTab === "cycles" ? (
            <AdminCyclesList
              adminCycles={adminCycles}
              cycleOwnerDraftById={cycleOwnerDraftById}
              setCycleOwnerDraftById={setCycleOwnerDraftById}
              managerOptions={managerOptions}
              userLabelById={userLabelById}
              onAdminUpdateCycleOwner={onAdminUpdateCycleOwner}
              onAdminSetCycleActive={onAdminSetCycleActive}
              onAdminDeleteCycle={onAdminDeleteCycle}
              cyclePeriodLabel={cyclePeriodLabel}
              toDateInputValue={toDateInputValue}
            />
          ) : null}

          {adminTab === "users" ? (
            <AdminUsersList
              adminUsers={adminUsers}
              userLabelById={userLabelById}
              teamLabelById={teamLabelById}
              isAdmin={isAdmin}
              adminResetDraft={adminResetDraft}
              setAdminResetDraft={setAdminResetDraft}
              onAdminToggleUserActive={onAdminToggleUserActive}
              onAdminResetPassword={onAdminResetPassword}
            />
          ) : null}

          {adminTab === "teams" ? (
            <AdminTeamsList
              adminTeams={adminTeams}
              setAdminTeams={setAdminTeams}
              onAdminUpdateTeam={onAdminUpdateTeam}
              onAdminDeleteTeam={onAdminDeleteTeam}
            />
          ) : null}
        </>
      )}
    </section>
  );
}
