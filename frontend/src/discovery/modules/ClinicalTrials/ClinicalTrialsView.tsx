import React, { useMemo, useState } from "react";

export type TrialProvider = "All" | "ClinicalTrials.gov" | "EU CTR" | "WHO ICTRP";

export interface ClinicalTrialRecord {
  record_id: string;
  provider: Exclude<TrialProvider, "All">;
  external_id: string;
  title: string;
  phase: string;
  status: string;
  axis_tags: string[];
}

export interface ClinicalTrialsViewProps {
  records?: ClinicalTrialRecord[];
}

const DEFAULT_TRIALS: ClinicalTrialRecord[] = [
  {
    record_id: "ct-nct06411820",
    provider: "ClinicalTrials.gov",
    external_id: "NCT06411820",
    title: "Phase II study of hypoxia-inducible factor blockade in solid tumors",
    phase: "PHASE2",
    status: "RECRUITING",
    axis_tags: ["hypoxia", "tumor_microenvironment"],
  },
  {
    record_id: "ct-euctr-2025-004112-19",
    provider: "EU CTR",
    external_id: "2025-004112-19",
    title: "Targeted IL-1/TNF modulation in refractory inflammatory cohorts",
    phase: "PHASE2",
    status: "ACTIVE_NOT_RECRUITING",
    axis_tags: ["inflammation", "tnf_il1"],
  },
  {
    record_id: "ct-ictrp-jprn-japic106122",
    provider: "WHO ICTRP",
    external_id: "JPRN-JapicCTI-256122",
    title: "Registry record for interferon-primed checkpoint combinations",
    phase: "PHASE1",
    status: "COMPLETED",
    axis_tags: ["interferon", "antigen_presentation"],
  },
];

export const ClinicalTrialsView: React.FC<ClinicalTrialsViewProps> = ({
  records = DEFAULT_TRIALS,
}) => {
  const [provider, setProvider] = useState<TrialProvider>("All");
  const [statusFilter, setStatusFilter] = useState<string>("ALL");

  const filtered = useMemo(() => {
    return records.filter((r) => {
      if (provider !== "All" && r.provider !== provider) return false;
      if (statusFilter !== "ALL" && r.status !== statusFilter) return false;
      return true;
    });
  }, [records, provider, statusFilter]);

  return (
    <section className="discovery-module" data-module="clinical-trials">
      <header className="discovery-module-header">
        <h3>Clinical Trials (Day 113)</h3>
        <div className="discovery-filters">
          <select
            aria-label="Trial registry"
            value={provider}
            onChange={(e) => setProvider(e.target.value as TrialProvider)}
          >
            <option value="All">All registries</option>
            <option value="ClinicalTrials.gov">ClinicalTrials.gov</option>
            <option value="EU CTR">EU CTR</option>
            <option value="WHO ICTRP">WHO ICTRP</option>
          </select>
          <select
            aria-label="Recruitment status"
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
          >
            <option value="ALL">All statuses</option>
            <option value="RECRUITING">RECRUITING</option>
            <option value="ACTIVE_NOT_RECRUITING">ACTIVE_NOT_RECRUITING</option>
            <option value="COMPLETED">COMPLETED</option>
          </select>
        </div>
      </header>
      <ul className="discovery-list">
        {filtered.map((item) => (
          <li key={item.record_id} className="discovery-card">
            <div className="discovery-meta">
              <span>{item.provider}</span>
              <span>{item.external_id}</span>
              <span>{item.phase} · {item.status}</span>
            </div>
            <strong>{item.title}</strong>
          </li>
        ))}
      </ul>
    </section>
  );
};

export default ClinicalTrialsView;
