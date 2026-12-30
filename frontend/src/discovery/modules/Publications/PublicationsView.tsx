import React, { useMemo, useState } from "react";

export type PublicationProvider = "All" | "PubMed" | "Europe PMC" | "bioRxiv";

export interface PublicationRecord {
  record_id: string;
  provider: Exclude<PublicationProvider, "All">;
  external_id: string;
  title: string;
  year: number;
  peer_reviewed: boolean;
  has_perturbation: boolean;
  axis_tags: string[];
}

export interface PublicationsViewProps {
  records?: PublicationRecord[];
}

const DEFAULT_PUBLICATIONS: PublicationRecord[] = [
  {
    record_id: "pub-pubmed-39011201",
    provider: "PubMed",
    external_id: "PMID:39011201",
    title: "HIF-1alpha and STAT3 crosstalk across tumor-associated macrophages",
    year: 2025,
    peer_reviewed: true,
    has_perturbation: true,
    axis_tags: ["inflammation", "hypoxia"],
  },
  {
    record_id: "pub-epmc-pmc1120491",
    provider: "Europe PMC",
    external_id: "PMCID:PMC1120491",
    title: "Type I interferon signaling kinetics during acute viral clearance",
    year: 2025,
    peer_reviewed: true,
    has_perturbation: true,
    axis_tags: ["interferon"],
  },
  {
    record_id: "pub-biorxiv-2026-0412",
    provider: "bioRxiv",
    external_id: "doi:10.1101/2026.01.14.575412",
    title: "Preprint spatial profiling of myeloid checkpoints in hypoxic niches",
    year: 2026,
    peer_reviewed: false,
    has_perturbation: false,
    axis_tags: ["hypoxia", "tumor_microenvironment"],
  },
];

export const PublicationsView: React.FC<PublicationsViewProps> = ({
  records = DEFAULT_PUBLICATIONS,
}) => {
  const [provider, setProvider] = useState<PublicationProvider>("All");
  const [query, setQuery] = useState("");

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    return records.filter((r) => {
      if (provider !== "All" && r.provider !== provider) return false;
      if (!q) return true;
      return (
        r.title.toLowerCase().includes(q) ||
        r.external_id.toLowerCase().includes(q) ||
        r.axis_tags.some((t) => t.toLowerCase().includes(q))
      );
    });
  }, [records, provider, query]);

  return (
    <section className="discovery-module" data-module="publications">
      <header className="discovery-module-header">
        <h3>Publications (Day 112)</h3>
        <div className="discovery-filters">
          <select
            aria-label="Publication source"
            value={provider}
            onChange={(e) => setProvider(e.target.value as PublicationProvider)}
          >
            <option value="All">All sources</option>
            <option value="PubMed">PubMed</option>
            <option value="Europe PMC">Europe PMC</option>
            <option value="bioRxiv">bioRxiv</option>
          </select>
          <input
            type="search"
            placeholder="Filter title, PMID, axis..."
            value={query}
            onChange={(e) => setQuery(e.target.value)}
          />
        </div>
      </header>
      <ul className="discovery-list">
        {filtered.map((item) => (
          <li key={item.record_id} className="discovery-card">
            <div className="discovery-meta">
              <span>{item.provider}</span>
              <span>{item.external_id}</span>
              <span>{item.peer_reviewed ? "Peer-reviewed" : "Preprint (non-causal)"}</span>
            </div>
            <strong>{item.title}</strong>
          </li>
        ))}
      </ul>
    </section>
  );
};

export default PublicationsView;
