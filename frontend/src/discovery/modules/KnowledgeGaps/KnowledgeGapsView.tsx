import React, { useMemo, useState } from "react";

export interface KnowledgeGapItem {
  snapshot_id: string;
  axis_id: string;
  missing_domains: string[];
  priority_score: number;
  recommendation: string;
}

export interface KnowledgeGapsViewProps {
  items?: KnowledgeGapItem[];
}

const DEFAULT_GAPS: KnowledgeGapItem[] = [
  {
    snapshot_id: "gap-hypoxia-perturb-datasets",
    axis_id: "hypoxia_cell_composition_integration",
    missing_domains: ["clinical_trials_results", "secreted_protein_perturbation"],
    priority_score: 0.88,
    recommendation: "Prioritize single-cell/secreted cytokine readouts paired with HIF blockade.",
  },
  {
    snapshot_id: "gap-tnf-il1-reproducibility",
    axis_id: "inflammation_tnf_il1_integration",
    missing_domains: ["independent_replication", "patents_freedom_to_operate"],
    priority_score: 0.74,
    recommendation: "Verify cross-cohort replication before elevating to causal claim.",
  },
];

export const KnowledgeGapsView: React.FC<KnowledgeGapsViewProps> = ({
  items = DEFAULT_GAPS,
}) => {
  const [minPriority, setMinPriority] = useState<number>(0);

  const filtered = useMemo(() => {
    return items
      .filter((g) => g.priority_score >= minPriority)
      .sort((a, b) => b.priority_score - a.priority_score);
  }, [items, minPriority]);

  return (
    <section className="discovery-module" data-module="knowledge-gaps">
      <header className="discovery-module-header">
        <h3>Knowledge Gaps (Day 116)</h3>
        <label>
          Min priority: {minPriority.toFixed(2)}
          <input
            type="range"
            min="0"
            max="0.9"
            step="0.1"
            value={minPriority}
            onChange={(e) => setMinPriority(Number(e.target.value))}
          />
        </label>
      </header>
      <ul className="discovery-list">
        {filtered.map((gap) => (
          <li key={gap.snapshot_id} className="discovery-card">
            <div className="discovery-meta">
              <span>{gap.axis_id}</span>
              <span>Priority {(gap.priority_score * 100).toFixed(0)}%</span>
            </div>
            <strong>{gap.recommendation}</strong>
            <div className="discovery-tags">Missing: {gap.missing_domains.join(", ")}</div>
          </li>
        ))}
      </ul>
    </section>
  );
};

export default KnowledgeGapsView;
