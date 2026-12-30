import React, { useCallback, useEffect, useMemo, useState } from "react";
import type { CellAtlasEntry, CellAtlasResponse } from "./types";

export interface CellAtlasProps {
  apiBase?: string;
}

const FALLBACK_CELLS: CellAtlasEntry[] = [
  {
    id: "treg",
    name: "Regulatory T Cell (Treg)",
    lineage: "CD4+ Lymphoid",
    markers: ["FOXP3", "CD25", "CTLA4"],
    states: ["resting", "activated-tissue"],
    interactions: ["IL-2 sink", "CTLA4-CD80/86 restraint"],
    evidenceTier: "HIGH",
    perturbationVerified: true,
  },
  {
    id: "macrophage-hypoxic",
    name: "Hypoxia-Adapted Macrophage",
    lineage: "Myeloid",
    markers: ["HIF1A", "VEGFA", "SPP1"],
    states: ["pro-inflammatory", "remodeling"],
    interactions: ["VEGF-KDR signaling", "lactate feedback"],
    evidenceTier: "MODERATE",
    perturbationVerified: false,
  },
];

export const CellAtlas: React.FC<CellAtlasProps> = ({
  apiBase = "/api/v1/learning",
}) => {
  const [items, setItems] = useState<CellAtlasEntry[]>(FALLBACK_CELLS);
  const [requiresPerturbation, setRequiresPerturbation] = useState<boolean>(true);
  const [query, setQuery] = useState<string>("");
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const loadCells = useCallback(async () => {
    setErrorMsg(null);
    try {
      const res = await fetch(`${apiBase}/atlas/cells`);
      if (!res.ok) {
        throw new Error(`GET /atlas/cells failed (${res.status})`);
      }
      const data = (await res.json()) as CellAtlasResponse;
      if (data.governance) {
        setRequiresPerturbation(
          Boolean(data.governance.requires_perturbation_for_causality)
        );
      }
      if (Array.isArray(data.items) && data.items.length > 0) {
        setItems(data.items);
      }
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Failed to load cell atlas");
    }
  }, [apiBase]);

  useEffect(() => {
    void loadCells();
  }, [loadCells]);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) {
      return items;
    }
    return items.filter(
      (entry) =>
        entry.name.toLowerCase().includes(q) ||
        entry.lineage.toLowerCase().includes(q) ||
        entry.markers.some((m) => m.toLowerCase().includes(q))
    );
  }, [items, query]);

  return (
    <section className="lr-atlas lr-cell-atlas" aria-label="Cell Atlas">
      <header className="lr-toolbar">
        <div>
          <h2>Cell Atlas</h2>
          <p className="lr-subtitle">
            Perturbation causality gate:{" "}
            <strong>{requiresPerturbation ? "Enforced" : "Advisory"}</strong>
          </p>
        </div>
        <input
          type="search"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Filter by cell, lineage, or marker"
          aria-label="Filter cells"
        />
      </header>

      {errorMsg && (
        <div className="lr-alert" role="alert">
          {errorMsg}
        </div>
      )}

      <div className="lr-card-grid">
        {filtered.map((entry) => (
          <article key={entry.id} className="lr-card" data-cell-id={entry.id}>
            <header className="lr-card-header">
              <h3>{entry.name}</h3>
              <span className="lr-tier" data-tier={entry.evidenceTier}>
                {entry.evidenceTier}
              </span>
            </header>
            <p className="lr-card-meta">
              Lineage: <strong>{entry.lineage}</strong> ·{" "}
              {entry.perturbationVerified
                ? "Perturbation verified"
                : "Candidate / observational only"}
            </p>
            <p>
              <strong>Markers:</strong> {entry.markers.join(", ")}
            </p>
            <p>
              <strong>States:</strong> {entry.states.join(", ")}
            </p>
            <p>
              <strong>Interactions:</strong> {entry.interactions.join("; ")}
            </p>
          </article>
        ))}
      </div>
    </section>
  );
};
