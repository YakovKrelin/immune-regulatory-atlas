import type { EvidenceTier } from "../../LearningLayout";
import type { AtlasGovernance } from "../CellAtlas/types";

export interface CytokineAtlasEntry {
  id: string;
  ligand: string;
  receptors: string[];
  measurementLevel: "transcript" | "protein" | "functional-assay";
  downstreamEffects: string[];
  evidenceTier: EvidenceTier;
  perturbationVerified: boolean;
}

export interface CytokineAtlasResponse {
  domain: "cytokines";
  items: CytokineAtlasEntry[];
  governance: AtlasGovernance;
}
