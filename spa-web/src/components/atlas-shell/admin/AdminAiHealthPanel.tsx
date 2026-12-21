import type { AdminAiHealthResponse, AdminPdfHealthResponse } from "@/lib/api";

type AdminAiHealthPanelProps = {
  adminHealthPending: boolean;
  onLoadAdminHealthConfig: () => void;
  onLoadAdminHealthLive: () => void;
  adminAiHealth: AdminAiHealthResponse | null;
  adminPdfHealth: AdminPdfHealthResponse | null;
};

export default function AdminAiHealthPanel({
  adminHealthPending,
  onLoadAdminHealthConfig,
  onLoadAdminHealthLive,
  adminAiHealth,
  adminPdfHealth,
}: AdminAiHealthPanelProps) {
  return (
    <>
      <p className="kicker" style={{ margin: 0 }}>
        AI/PDF health
      </p>
      <div style={{ display: "flex", gap: "0.45rem", marginTop: "0.45rem", flexWrap: "wrap" }}>
        <button
          className="primary-button"
          type="button"
          disabled={adminHealthPending}
          onClick={onLoadAdminHealthConfig}
        >
          {adminHealthPending ? "Checking..." : "Check Config Only"}
        </button>
        <button
          className="primary-button"
          type="button"
          disabled={adminHealthPending}
          onClick={onLoadAdminHealthLive}
        >
          {adminHealthPending ? "Checking..." : "Run Live Probe"}
        </button>
      </div>
      {adminAiHealth ? (
        <div style={{ marginTop: "0.55rem", border: "1px solid var(--line)", borderRadius: 10, padding: "0.55rem" }}>
          <div style={{ fontSize: "0.84rem", color: "var(--ink-soft)" }}>AI Provider</div>
          <p style={{ margin: "0.2rem 0 0" }}>
            {String(adminAiHealth.provider || "unknown")} - status: {String(adminAiHealth.status || "unknown")}
          </p>
          <p style={{ margin: "0.2rem 0 0", color: "var(--ink-soft)" }}>
            {String(adminAiHealth.probe_message || adminAiHealth.config_message || "")}
          </p>
        </div>
      ) : null}
      {adminPdfHealth ? (
        <div style={{ marginTop: "0.55rem", border: "1px solid var(--line)", borderRadius: 10, padding: "0.55rem" }}>
          <div style={{ fontSize: "0.84rem", color: "var(--ink-soft)" }}>PDF Runtime</div>
          <p style={{ margin: "0.2rem 0 0" }}>
            method: {String(adminPdfHealth.method || "unknown")} - supported: {adminPdfHealth.supported_method ? "yes" : "no"}
          </p>
          <p style={{ margin: "0.2rem 0 0", color: "var(--ink-soft)" }}>
            playwright: {adminPdfHealth.playwright_available ? "available" : "missing"} - pdfshift key:{" "}
            {adminPdfHealth.pdfshift_api_key_configured ? "set" : "missing"}
          </p>
        </div>
      ) : null}
    </>
  );
}
