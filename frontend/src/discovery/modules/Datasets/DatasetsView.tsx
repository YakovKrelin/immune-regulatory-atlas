import React, { useMemo, useState } from "react";

export type DatasetProvider = "All" | "GEO" | "SRA" | "ImmPort";

export interface DatasetRecord {
  record_id: string;
  provider: Exclude<DatasetProvider, "All">;
  external_id: string;
  title: string;
  modality: string;
  has_perturbation: boolean;
  axis_tags: string[];
}

export interface DatasetsViewProps {
  records?: DatasetRecord[];
}

const DEFAULT_DATASETS: DatasetRecord[] = [
  {
    record_id: "ds-geo-gse281402",
    provider: "GEO",
    external_id: "GSE281402",
    title: "Bulk and spatial RNA-seq of hypoxic myeloid compartments",
    modality: "RNA-seq",
    has_perturbation: true,
    axis_tags: ["inflammation", "hypoxia"],
  },
  {
    record_id: "ds-sra-srp519084",
    provider: "SRA",
    external_id: "SRP519084",
    title: "Perturb-seq reads from CRISPR cytokine-receptor screens",
    modality: "Perturb-seq",
    has_perturbation: true,
    axis_tags: ["interferon", "antigen_presentation"],
  },
  {
    record_id: "ds-immport-sdy2410",
    provider: "ImmPort",
    external_id: "SDY2410",
    title: "Flow cytometry and serum cytokine panels in immune checkpoint cohorts",
    modality: "CyTOF/Luminex",
    has_perturbation: false,
    axis_tags: ["immune_regulation", "systemic"],
  },
];

export const DatasetsView: React.FC<DatasetsViewProps> = ({
  records = DEFAULT_DATASETS,
}) => {
  const [provider, setProvider] = useState<DatasetProvider>("All");

  const filtered = useMemo(() => {
    if (provider === "All") return records;
    return records.filter((r) => r.provider === provider);
  }, [records, provider]);

  return (
    <section className="discovery-module" data-module="datasets">
      <header className="discovery-module-header">
        <h3>Datasets (Day 115)</h3>
        <select
          aria-label="Dataset repository"
          value={provider}
          onChange={(e) => setProvider(e.target.value as DatasetProvider)}
        >
          <option value="All">All repositories</option>
          <option value="GEO">GEO</option>
          <option value="SRA">SRA</option>
          <option value="ImmPort">ImmPort</option>
        </select>
      </header>
      <ul className="discovery-list">
        {filtered.map((item) => (
          <li key={item.record_id} className="discovery-card">
            <div className="discovery-meta">
              <span>{item.provider}</span>
              <span>{item.external_id}</span>
              <span>{item.modality}</span>
              <span>{item.has_perturbation ? "Perturbation" : "Observational"}</span>
            </div>
            <strong>{item.title}</strong>
          </li>
        ))}
      </ul>
    </section>
  );
};

export default DatasetsView;
