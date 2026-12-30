import React, { useMemo, useState } from "react";

export type RetractionFilter = "all" | "retraction" | "correction" | "update";

export interface RetractionAlertItem {
  alert_id: string;
  external_id: string;
  status: Exclude<RetractionFilter, "all">;
  severity: "warning" | "critical";
  summary: string;
}

export interface RetractionsViewProps {
  alerts?: RetractionAlertItem[];
}

const DEFAULT_ALERTS: RetractionAlertItem[] = [
  {
    alert_id: "ret-2026-001",
    external_id: "doi:10.1101/2026.01.14.575412",
    status: "update",
    severity: "warning",
    summary: "Posted as preprint without peer review; verify against final journal record.",
  },
  {
    alert_id: "ret-2026-002",
    external_id: "PMID:31004912",
    status: "correction",
    severity: "warning",
    summary: "Corrigendum issued for supplementary cytokine axis labels.",
  },
  {
    alert_id: "ret-2026-003",
    external_id: "PMID:28991004",
    status: "retraction",
    severity: "critical",
    summary: "Retracted source record; excluded from evidence scoring and causal synthesis.",
  },
];

export const RetractionsView: React.FC<RetractionsViewProps> = ({
  alerts = DEFAULT_ALERTS,
}) => {
  const [statusFilter, setStatusFilter] = useState<RetractionFilter>("all");

  const filtered = useMemo(() => {
    if (statusFilter === "all") return alerts;
    return alerts.filter((a) => a.status === statusFilter);
  }, [alerts, statusFilter]);

  return (
    <section className="discovery-module" data-module="retractions">
      <header className="discovery-module-header">
        <h3>Retractions &amp; Updates (Day 117)</h3>
        <select
          aria-label="Notice type"
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value as RetractionFilter)}
        >
          <option value="all">All notices</option>
          <option value="retraction">Retractions</option>
          <option value="correction">Corrections</option>
          <option value="update">Updates</option>
        </select>
      </header>
      <ul className="discovery-list">
        {filtered.map((item) => (
          <li key={item.alert_id} className="discovery-card" data-severity={item.severity}>
            <div className="discovery-meta">
              <span>{item.status.toUpperCase()}</span>
              <span>{item.external_id}</span>
              <span>{item.severity}</span>
            </div>
            <strong>{item.summary}</strong>
          </li>
        ))}
      </ul>
    </section>
  );
};

export default RetractionsView;
