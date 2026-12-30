import React, { useMemo, useState } from "react";

export type PatentOffice = "All" | "USPTO" | "EPO" | "WIPO";

export interface PatentRecord {
  record_id: string;
  provider: Exclude<PatentOffice, "All">;
  external_id: string;
  title: string;
  jurisdiction: string;
  filing_year: number;
  axis_tags: string[];
}

export interface PatentsViewProps {
  records?: PatentRecord[];
}

const DEFAULT_PATENTS: PatentRecord[] = [
  {
    record_id: "pat-uspto-12194810",
    provider: "USPTO",
    external_id: "US-12194810-B2",
    title: "Bispecific modulators restoring MHC-I presentation in low-oxygen stroma",
    jurisdiction: "US",
    filing_year: 2025,
    axis_tags: ["hypoxia", "antigen_presentation"],
  },
  {
    record_id: "pat-epo-ep4491022",
    provider: "EPO",
    external_id: "EP4491022A1",
    title: "Formulations combining regulatory T-cell stabilizers and cytokine traps",
    jurisdiction: "EP",
    filing_year: 2025,
    axis_tags: ["immune_regulation", "tnf_il1"],
  },
  {
    record_id: "pat-wipo-wo2026018442",
    provider: "WIPO",
    external_id: "WO2026018442A1",
    title: "Adaptive dosing regimens for sequential interferon-pathway agonists",
    jurisdiction: "WO",
    filing_year: 2026,
    axis_tags: ["interferon", "systemic"],
  },
];

export const PatentsView: React.FC<PatentsViewProps> = ({
  records = DEFAULT_PATENTS,
}) => {
  const [office, setOffice] = useState<PatentOffice>("All");

  const filtered = useMemo(() => {
    if (office === "All") return records;
    return records.filter((r) => r.provider === office);
  }, [records, office]);

  return (
    <section className="discovery-module" data-module="patents">
      <header className="discovery-module-header">
        <h3>Patents (Day 114)</h3>
        <div className="discovery-filters">
          <select
            aria-label="Patent office"
            value={office}
            onChange={(e) => setOffice(e.target.value as PatentOffice)}
          >
            <option value="All">All offices</option>
            <option value="USPTO">USPTO</option>
            <option value="EPO">EPO</option>
            <option value="WIPO">WIPO</option>
          </select>
        </div>
      </header>
      <ul className="discovery-list">
        {filtered.map((item) => (
          <li key={item.record_id} className="discovery-card">
            <div className="discovery-meta">
              <span>{item.provider}</span>
              <span>{item.external_id}</span>
              <span>{item.jurisdiction} · {item.filing_year}</span>
            </div>
            <strong>{item.title}</strong>
          </li>
        ))}
      </ul>
    </section>
  );
};

export default PatentsView;
