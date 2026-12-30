import React, { useCallback, useEffect, useState } from "react";
import type { VisualDiagramNode, VisualsResponse, VisualTimelineStage } from "./types";

export interface VisualLearningProps {
  apiBase?: string;
}

const FALLBACK_TIMELINES: VisualTimelineStage[] = [
  {
    id: "stage-obs",
    label: "Observational Co-Expression",
    window: "t0 - baseline",
    stateSummary: "Identifies candidate modules without establishing causal direction.",
    evidenceTier: "LOW",
  },
  {
    id: "stage-pert",
    label: "Targeted Perturbation",
    window: "t1 - intervention",
    stateSummary: "Tests knockout, CRISPR, or cytokine blockade against paired controls.",
    evidenceTier: "HIGH",
  },
];

const FALLBACK_DIAGRAMS: VisualDiagramNode[] = [
  {
    id: "diag-abstention-gate",
    title: "Abstention & Conflict Gate",
    domain: "epistemic-audit",
    perturbationGated: true,
    notes: "Routes contradictory or unperturbed edges to explicit abstention.",
  },
  {
    id: "diag-axis-bridge",
    title: "Primary-to-Secondary Axis Bridge",
    domain: "cross-axis",
    perturbationGated: false,
    notes: "Preserves YAML axis reuse without duplicating schema definitions.",
  },
];

export const VisualLearning: React.FC<VisualLearningProps> = ({
  apiBase = "/api/v1/learning",
}) => {
  const [timelines, setTimelines] = useState<VisualTimelineStage[]>(FALLBACK_TIMELINES);
  const [diagrams, setDiagrams] = useState<VisualDiagramNode[]>(FALLBACK_DIAGRAMS);
  const [activeStageId, setActiveStageId] = useState<string>(FALLBACK_TIMELINES[0].id);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const loadVisuals = useCallback(async () => {
    setErrorMsg(null);
    try {
      const res = await fetch(`${apiBase}/visuals`);
      if (!res.ok) {
        throw new Error(`GET /visuals failed (${res.status})`);
      }
      const data = (await res.json()) as VisualsResponse;
      if (Array.isArray(data.timelines) && data.timelines.length > 0) {
        setTimelines(data.timelines);
        setActiveStageId(data.timelines[0].id);
      }
      if (Array.isArray(data.diagrams) && data.diagrams.length > 0) {
        setDiagrams(data.diagrams);
      }
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Failed to load visual learning data");
    }
  }, [apiBase]);

  useEffect(() => {
    void loadVisuals();
  }, [loadVisuals]);

  const activeStage =
    timelines.find((t) => t.id === activeStageId) ?? timelines[0] ?? null;

  return (
    <section className="lr-visuals" aria-label="Visual Learning">
      <header className="lr-toolbar">
        <div>
          <h2>Visual Learning</h2>
          <p className="lr-subtitle">
            Interactive timelines and circuit diagrams tied to epistemic evidence gates.
          </p>
        </div>
      </header>

      {errorMsg && (
        <div className="lr-alert" role="alert">
          {errorMsg}
        </div>
      )}

      <div className="lr-timeline-strip" role="group" aria-label="Timeline stages">
        {timelines.map((stage) => (
          <button
            key={stage.id}
            type="button"
            aria-pressed={activeStage?.id === stage.id}
            onClick={() => setActiveStageId(stage.id)}
          >
            <span>{stage.window}</span>
            <strong>{stage.label}</strong>
          </button>
        ))}
      </div>

      {activeStage && (
        <article className="lr-card lr-stage-inspector" data-stage-id={activeStage.id}>
          <header className="lr-card-header">
            <h3>{activeStage.label}</h3>
            <span className="lr-tier" data-tier={activeStage.evidenceTier}>
              {activeStage.evidenceTier}
            </span>
          </header>
          <p className="lr-card-meta">Window: {activeStage.window}</p>
          <p>{activeStage.stateSummary}</p>
        </article>
      )}

      <div className="lr-card-grid">
        {diagrams.map((diag) => (
          <article key={diag.id} className="lr-card" data-diagram-id={diag.id}>
            <header className="lr-card-header">
              <h3>{diag.title}</h3>
              <span className="lr-badge">
                {diag.perturbationGated ? "Perturbation-gated" : "Schema-linked"}
              </span>
            </header>
            <p className="lr-card-meta">Domain: {diag.domain}</p>
            <p>{diag.notes}</p>
          </article>
        ))}
      </div>
    </section>
  );
};
