import type { EvidenceTier } from "../../LearningLayout";

export interface QuizQuestion {
  id: string;
  prompt: string;
  evidence_tier: EvidenceTier;
  rationale: string;
}

export interface QuizResponse {
  quiz_id: string;
  title: string;
  questions: QuizQuestion[];
}

export interface QuizFeedbackItem {
  id: string;
  correct: boolean;
  evidence_tier: EvidenceTier;
  rationale: string;
}

export interface QuizAttemptSummary {
  id: number;
  learner_id: string;
  quiz_id: string;
  score: number;
  max_score: number;
  submitted_at: string;
}

export interface QuizSubmitResponse {
  attempt: QuizAttemptSummary;
  feedback: QuizFeedbackItem[];
}
