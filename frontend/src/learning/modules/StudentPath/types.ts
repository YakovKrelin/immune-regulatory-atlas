import type { EvidenceTier, LearningLevel } from "../../LearningLayout";

export type ProgressStatus = "not_started" | "in_progress" | "completed";

export interface LearningModuleItem {
  id: string;
  route: string;
  day: number;
  title: string;
  level: LearningLevel;
  evidenceTier: EvidenceTier;
  requiresPerturbation: boolean;
  prerequisites: string[];
}

export interface LearningProgressRecord {
  learner_id: string;
  module_id: string;
  status: ProgressStatus;
  completion_pct: number;
  updated_at: string;
}

export interface PathsResponse {
  learner_id: string;
  levels: LearningLevel[];
  modules: LearningModuleItem[];
  progress: LearningProgressRecord[];
}
