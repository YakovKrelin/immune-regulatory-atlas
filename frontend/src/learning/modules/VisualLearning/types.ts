import type { EvidenceTier } from "../../LearningLayout";

export interface VisualTimelineStage {
  id: string;
  label: string;
  window: string;
  stateSummary: string;
  evidenceTier: EvidenceTier;
}

export interface VisualDiagramNode {
  id: string;
  title: string;
  domain: string;
  perturbationGated: boolean;
  notes: string;
}

export interface VisualsResponse {
  timelines: VisualTimelineStage[];
  diagrams: VisualDiagramNode[];
}
