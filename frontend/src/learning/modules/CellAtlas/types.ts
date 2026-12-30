import type { EvidenceTier } from "../../LearningLayout";

export interface AtlasGovernance {
  requires_perturbation_for_causality: boolean;
  supported_tiers: EvidenceTier[];
}

export interface CellAtlasEntry {
  id: string;
  name: string;
  lineage: string;
  markers: string[];
  states: string[];
  interactions: string[];
  evidenceTier: EvidenceTier;
  perturbationVerified: boolean;
}

export interface CellAtlasResponse {
  domain: "cells";
  items: CellAtlasEntry[];
  governance: AtlasGovernance;
}
