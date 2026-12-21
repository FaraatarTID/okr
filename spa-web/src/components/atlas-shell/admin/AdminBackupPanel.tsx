import type { Dispatch, SetStateAction } from "react";

import type { AdminDbRestoreResponse } from "@/lib/api";

type AdminBackupPanelProps = {
  adminBackupPending: boolean;
  onAdminBackupExport: () => void;
  setAdminBackupFile: Dispatch<SetStateAction<File | null>>;
  setAdminBackupRestoreResult: Dispatch<SetStateAction<AdminDbRestoreResponse | null>>;
  adminBackupConfirm: string;
  setAdminBackupConfirm: Dispatch<SetStateAction<string>>;
  onAdminBackupRestore: () => void;
  adminBackupRestoreResult: AdminDbRestoreResponse | null;
  formatOptionalDate: (value: unknown) => string;
};

export default function AdminBackupPanel({
  adminBackupPending,
  onAdminBackupExport,
  setAdminBackupFile,
  setAdminBackupRestoreResult,
  adminBackupConfirm,
  setAdminBackupConfirm,
  onAdminBackupRestore,
  adminBackupRestoreResult,
  formatOptionalDate,
}: AdminBackupPanelProps) {
  return (
    <>
      <p className="kicker" style={{ margin: 0 }}>
        Database backup/restore
      </p>
      <p style={{ margin: "0.35rem 0 0", color: "var(--ink-soft)" }}>
        Restore is guarded and requires `OKR_ENABLE_DIRECT_DB_RESTORE=true` plus non-production runtime.
      </p>
      <button
        className="primary-button"
        type="button"
        onClick={onAdminBackupExport}
        disabled={adminBackupPending}
        style={{ marginTop: "0.5rem" }}
      >
        {adminBackupPending ? "Working..." : "Download Backup JSON"}
      </button>
      <div style={{ marginTop: "0.6rem" }}>
        <input
          type="file"
          accept=".json,application/json"
          onChange={(event) => {
            const file = event.target.files?.[0] || null;
            setAdminBackupFile(file);
            setAdminBackupRestoreResult(null);
          }}
        />
      </div>
      <input
        className="input"
        value={adminBackupConfirm}
        onChange={(event) => setAdminBackupConfirm(event.target.value)}
        placeholder='Type RESTORE to confirm'
        style={{ marginTop: "0.45rem" }}
      />
      <button
        className="primary-button"
        type="button"
        onClick={onAdminBackupRestore}
        disabled={adminBackupPending}
        style={{ marginTop: "0.5rem" }}
      >
        {adminBackupPending ? "Working..." : "Restore Backup"}
      </button>
      {adminBackupRestoreResult ? (
        <div style={{ marginTop: "0.55rem", border: "1px solid var(--line)", borderRadius: 10, padding: "0.55rem" }}>
          <div style={{ fontSize: "0.84rem", color: "var(--ink-soft)" }}>Restore summary</div>
          <p style={{ margin: "0.2rem 0 0" }}>Format: {String(adminBackupRestoreResult.format || "-")}</p>
          <p style={{ margin: "0.2rem 0 0" }}>
            Exported at: {formatOptionalDate(adminBackupRestoreResult.exported_at)}
          </p>
          <details style={{ marginTop: "0.3rem" }}>
            <summary style={{ cursor: "pointer", fontSize: "0.84rem", color: "var(--ink-soft)" }}>
              Restored row counts
            </summary>
            <pre style={{ margin: "0.3rem 0 0", whiteSpace: "pre-wrap", fontSize: "0.8rem" }}>
              {JSON.stringify(adminBackupRestoreResult.restored_counts || {}, null, 2)}
            </pre>
          </details>
        </div>
      ) : null}
    </>
  );
}
