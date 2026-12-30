import React, { useCallback, useEffect, useMemo, useState } from "react";
import type { CytokineAtlasEntry, CytokineAtlasResponse } from "./types";

export interface CytokineAtlasProps {
  apiBase?: string;
}

const FALLBACK_CYTOKINES: CytokineAtlasEntry[] = [
  {
    id: "il-10",
    ligand: "IL-10",
    receptors: ["IL10RA", "IL10RB"],
    measurementLevel: "functional-assay",
    downstreamEffects: ["STAT3 anti-inflammatory program", "MHC-II downregulation"],
    evidenceTier: "HIGH",
    perturbationVerified: true,
  },
  {
    id: "il-1b",
    ligand: "IL-1beta",
    receptors: ["IL1R1", "IL1RAP"],
    measurementLevel: "protein",
    downstreamEffects: ["MyD88/NF-kB activation", "acute-phase amplification"],
    evidenceTier: "MODERATE",
    perturbationVerified: false,
  },
];

export const CytokineAtlas: React.FC<CytokineAtlasProps> = ({
  apiBase = "/api/v1/learning",
}) => {
  const [items, setItems] = useState<CytokineAtlasEntry[]>(FALLBACK_CYTOKINES);
  const [onlyVerified, setOnlyVerified] = useState<boolean>(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const loadCytokines = useCallback(async () => {
    setErrorMsg(null);
    try {
      const res = await fetch(`${apiBase}/atlas/cytokines`);
      if (!res.ok) {
        throw new Error(`GET /atlas/cytokines failed (${res.status})`);
      }
      const data = (await res.json()) as CytokineAtlasResponse;
      if (Array.isArray(data.items) && data.items.length > 0) {
        setItems(data.items);
      }
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Failed to load cytokine atlas");
    }
  }, [apiBase]);

  useEffect(() => {
    void loadCytokines();
  }, [loadCytokines]);

  const visibleItems = useMemo(() => {
    if (!onlyVerified) {
      return items;
    }
    return items.filter((c) => c.perturbationVerified);
  }, [items, onlyVerified]);

  return (
    <section className="lr-atlas lr-cytokine-atlas" aria-label="Cytokine Atlas">
      <header className="lr-toolbar">
        <div>
          <h2>Cytokine Atlas</h2>
          <p className="lr-subtitle">
            Ligands, receptor complexes, measurement modality, and downstream effects.
          </p>
        </div>
        <label className="lr-toggle">
          <input
            type="checkbox"
            checked={onlyVerified}
            onChange={(e) => setOnlyVerified(e.target.checked)}
          />
          Perturbation-verified only
        </label>
      </header>

      {errorMsg && (
        <div className="lr-alert" role="alert">
          {errorMsg}
        </div>
      )}

      <div className="lr-card-grid">
        {visibleItems.map((entry) => (
          <article key={entry.id} className="lr-card" data-cytokine-id={entry.id}>
            <header className="lr-card-header">
              <h3>{entry.ligand}</h3>
              <span className="lr-tier" data-tier={entry.evidenceTier}>
                {entry.evidenceTier}
              </span>
            </header>
            <p className="lr-card-meta">
              Receptors: <strong>{entry.receptors.join(" / ")}</strong> · Modality:{" "}
              <code>{entry.measurementLevel}</code>
            </p>
            <p className="lr-status">
              {entry.perturbationVerified
                ? "Perturbation verified"
                : "Candidate / observational only"}
            </p>
            <p>
              <strong>Downstream effects:</strong> {entry.downstreamEffects.join("; ")}
            </p>
          </article>
        ))}
      </div>
    </section>
  );
};
