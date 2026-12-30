import type { EvidenceTier } from "../../LearningLayout";

export type AbstentionMode = "explicit" | "advisory" | "not_required";

export interface CaseStudyEntry {
  id: string;
  title: string;
  domain: "cells" | "pathways" | "cytokines" | "cross-axis";
  evidenceTier: EvidenceTier;
  perturbationVerified: boolean;
  abstentionRecommended: boolean;
  contextChecks: string[];
  guidedQuestions: string[];
  summary: string;
}

export interface CaseLibraryResponse {
  cases: CaseStudyEntry[];
  abstention_policy: AbstentionMode;
}
