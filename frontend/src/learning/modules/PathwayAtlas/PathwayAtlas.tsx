import React, { useCallback, useEffect, useMemo, useState } from "react";
import type { AxisKind, PathwayAtlasEntry, PathwayAtlasResponse } from "./types";

export interface PathwayAtlasProps {
  apiBase?: string;
}

const FALLBACK_PATHWAYS: PathwayAtlasEntry[] = [
  {
    id: "inflammation_hypoxia_integration",
    name: "Inflammation-Hypoxia Axis Integration",
    circuit: "HIF1A / NF-kB cross-talk",
    primaryAxes: ["axis_1_innate_sensing", "axis_4_metabolic_stress"],
    secondaryAxes: ["axis_sec_2_tissue_remodeling"],
    evidenceTier: "MODERATE",
    perturbationVerified: false,
    rationale:
      "Cross-axis link references YAML definitions; causal direction stays gated without perturbation.",
  },
  {
    id: "jak_stat_treg_balance",
    name: "JAK-STAT Treg Homeostasis Circuit",
    circuit: "IL2RA / STAT5 feedback",
    primaryAxes: ["axis_2_adaptive_tolerance"],
    secondaryAxes: ["axis_sec_1_cytokine_buffering"],
    evidenceTier: "HIGH",
    perturbationVerified: true,
    rationale:
      "Supported by receptor-blockade and STAT5 conditional-knockout evidence.",
  },
];

export const PathwayAtlas: React.FC<PathwayAtlasProps> = ({
  apiBase = "/api/v1/learning",
}) => {
  const [items, setItems] = useState<PathwayAtlasEntry[]>(FALLBACK_PATHWAYS);
  const [axisFilter, setAxisFilter] = useState<"all" | AxisKind>("all");
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const loadPathways = useCallback(async () => {
    setErrorMsg(null);
    try {
      const res = await fetch(`${apiBase}/atlas/pathways`);
      if (!res.ok) {
        throw new Error(`GET /atlas/pathways failed (${res.status})`);
      }
      const data = (await res.json()) as PathwayAtlasResponse;
      if (Array.isArray(data.items) && data.items.length > 0) {
        setItems(data.items);
      }
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Failed to load pathway atlas");
    }
  }, [apiBase]);

  useEffect(() => {
    void loadPathways();
  }, [loadPathways]);

  const filtered = useMemo(() => {
    if (axisFilter === "primary") {
      return items.filter((p) => p.primaryAxes.length > 0);
    }
    if (axisFilter === "secondary") {
      return items.filter((p) => p.secondaryAxes.length > 0);
    }
    return items;
  }, [items, axisFilter]);

  return (
    <section className="lr-atlas lr-pathway-atlas" aria-label="Pathway Atlas">
      <header className="lr-toolbar">
        <div>
          <h2>Pathway Atlas</h2>
          <p className="lr-subtitle">
            Cross-axis links reuse primary (8) and secondary (8) YAML definitions.
          </p>
        </div>
        <div className="lr-level-filters" role="group" aria-label="Filter by axis kind">
          <button
            type="button"
            aria-pressed={axisFilter === "all"}
            onClick={() => setAxisFilter("all")}
          >
            All axes
          </button>
          <button
            type="button"
            aria-pressed={axisFilter === "primary"}
            onClick={() => setAxisFilter("primary")}
          >
            Primary
          </button>
          <button
            type="button"
            aria-pressed={axisFilter === "secondary"}
            onClick={() => setAxisFilter("secondary")}
          >
            Secondary
          </button>
        </div>
      </header>

      {errorMsg && (
        <div className="lr-alert" role="alert">
          {errorMsg}
        </div>
      )}

      <div className="lr-card-grid">
        {filtered.map((entry) => (
          <article key={entry.id} className="lr-card" data-pathway-id={entry.id}>
            <header className="lr-card-header">
              <h3>{entry.name}</h3>
              <span className="lr-tier" data-tier={entry.evidenceTier}>
                {entry.evidenceTier}
              </span>
            </header>
            <p className="lr-card-meta">
              Circuit: <strong>{entry.circuit}</strong> ·{" "}
              {entry.perturbationVerified ? "Perturbation verified" : "Abstention-aware"}
            </p>
            <p>
              <strong>Primary axes:</strong> {entry.primaryAxes.join(", ") || "None"}
            </p>
            <p>
              <strong>Secondary axes:</strong> {entry.secondaryAxes.join(", ") || "None"}
            </p>
            <p className="lr-rationale">{entry.rationale}</p>
          </article>
        ))}
      </div>
    </section>
  );
};
