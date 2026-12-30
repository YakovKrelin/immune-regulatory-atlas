import type { EvidenceTier } from "../../LearningLayout";
import type { AtlasGovernance } from "../CellAtlas/types";

export type AxisKind = "primary" | "secondary";

export interface PathwayAtlasEntry {
  id: string;
  name: string;
  circuit: string;
  primaryAxes: string[];
  secondaryAxes: string[];
  evidenceTier: EvidenceTier;
  perturbationVerified: boolean;
  rationale: string;
}

export interface PathwayAtlasResponse {
  domain: "pathways";
  items: PathwayAtlasEntry[];
  governance: AtlasGovernance;
}
