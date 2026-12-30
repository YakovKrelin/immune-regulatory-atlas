import React, { useCallback, useEffect, useState } from "react";
import type { QuizFeedbackItem, QuizQuestion, QuizResponse, QuizSubmitResponse } from "./types";

export interface QuizAssessmentProps {
  learnerId?: string;
  quizId?: string;
  apiBase?: string;
}

const OPTION_CHOICES = [
  { value: "perturbation_verified", label: "Perturbation-verified causal evidence" },
  { value: "observational_only", label: "Observational co-expression only" },
  { value: "abstention", label: "Explicit abstention under high uncertainty" },
] as const;

export const QuizAssessment: React.FC<QuizAssessmentProps> = ({
  learnerId = "default-learner",
  quizId = "epistemic-guardrails-v1",
  apiBase = "/api/v1/learning",
}) => {
  const [title, setTitle] = useState<string>("Evidence Tiers & Perturbation Boundaries");
  const [questions, setQuestions] = useState<QuizQuestion[]>([]);
  const [answers, setAnswers] = useState<Record<string, string>>({});
  const [feedback, setFeedback] = useState<QuizFeedbackItem[]>([]);
  const [scoreSummary, setScoreSummary] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState<boolean>(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const loadQuiz = useCallback(async () => {
    setErrorMsg(null);
    try {
      const res = await fetch(`${apiBase}/quiz?quiz_id=${encodeURIComponent(quizId)}`);
      if (!res.ok) {
        throw new Error(`GET /quiz failed (${res.status})`);
      }
      const data = (await res.json()) as QuizResponse;
      setTitle(data.title);
      setQuestions(data.questions ?? []);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Failed to load quiz");
    }
  }, [apiBase, quizId]);

  useEffect(() => {
    void loadQuiz();
  }, [loadQuiz]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    setErrorMsg(null);
    try {
      const res = await fetch(`${apiBase}/quiz/submit`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          learner_id: learnerId,
          quiz_id: quizId,
          answers,
        }),
      });
      if (!res.ok) {
        throw new Error(`POST /quiz/submit failed (${res.status})`);
      }
      const data = (await res.json()) as QuizSubmitResponse;
      setFeedback(data.feedback ?? []);
      setScoreSummary(
        `Score: ${data.attempt.score} / ${data.attempt.max_score}`
      );
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Failed to submit quiz");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <section className="lr-quiz" aria-label="Quiz & Assessment">
      <header className="lr-toolbar">
        <div>
          <h2>{title}</h2>
          <p className="lr-subtitle">
            Quiz ID: <code>{quizId}</code> · Answers are graded server-side against evidence gates.
          </p>
        </div>
        {scoreSummary && <span className="lr-badge">{scoreSummary}</span>}
      </header>

      {errorMsg && (
        <div className="lr-alert" role="alert">
          {errorMsg}
        </div>
      )}

      <form onSubmit={(e) => void handleSubmit(e)} className="lr-quiz-form">
        {questions.map((q, idx) => {
          const itemFeedback = feedback.find((f) => f.id === q.id);
          return (
            <fieldset key={q.id} className="lr-card">
              <legend>
                Q{idx + 1}. {q.prompt}{" "}
                <span className="lr-tier" data-tier={q.evidence_tier}>
                  {q.evidence_tier}
                </span>
              </legend>

              <div className="lr-options">
                {OPTION_CHOICES.map((opt) => (
                  <label key={opt.value}>
                    <input
                      type="radio"
                      name={q.id}
                      value={opt.value}
                      checked={answers[q.id] === opt.value}
                      onChange={() =>
                        setAnswers((prev) => ({ ...prev, [q.id]: opt.value }))
                      }
                    />
                    {opt.label}
                  </label>
                ))}
              </div>

              {itemFeedback && (
                <p className="lr-rationale" data-correct={String(itemFeedback.correct)}>
                  <strong>{itemFeedback.correct ? "Correct" : "Needs review"}:</strong>{" "}
                  {itemFeedback.rationale}
                </p>
              )}
            </fieldset>
          );
        })}

        <button type="submit" disabled={submitting || questions.length === 0}>
          {submitting ? "Submitting..." : "Submit Assessment"}
        </button>
      </form>
    </section>
  );
};
