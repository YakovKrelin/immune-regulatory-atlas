import React, { useCallback, useEffect, useMemo, useState } from "react";
import type { AbstentionMode, CaseLibraryResponse, CaseStudyEntry } from "./types";

export interface CaseLibraryProps {
  apiBase?: string;
}

const FALLBACK_CASES: CaseStudyEntry[] = [
  {
    id: "case-treg-il2-sink",
    title: "IL-2 Deprivation by Activated Tregs",
    domain: "cytokines",
    evidenceTier: "HIGH",
    perturbationVerified: true,
    abstentionRecommended: false,
    contextChecks: [
      "Confirm CD25 surface density across effector vs. regulatory subsets",
      "Verify IL-2 neutralization controls in paired assays",
    ],
    guidedQuestions: [
      "Which receptor subunit distinguishes high-affinity IL-2 consumption?",
      "What confounding factor mimics sink-mediated suppression in vitro?",
    ],
    summary:
      "Perturbation-backed scenario showing how high-affinity IL2RA capture restrains effector expansion.",
  },
  {
    id: "case-hypoxia-conflict",
    title: "Contradictory HIF1A Co-Expression Without Perturbation",
    domain: "cross-axis",
    evidenceTier: "LOW",
    perturbationVerified: false,
    abstentionRecommended: true,
    contextChecks: [
      "Check whether tissue oxygenation metadata is harmonized",
      "Confirm absence of knockout or pharmacological rescue evidence",
    ],
    guidedQuestions: [
      "Why must causal direction abstain when bulk correlations conflict?",
      "Which follow-up perturbation resolves directionality?",
    ],
    summary:
      "Abstention drill illustrating why conflicting observational cohorts cannot be merged into a causal claim.",
  },
];

export const CaseLibrary: React.FC<CaseLibraryProps> = ({
  apiBase = "/api/v1/learning",
}) => {
  const [cases, setCases] = useState<CaseStudyEntry[]>(FALLBACK_CASES);
  const [policy, setPolicy] = useState<AbstentionMode>("explicit");
  const [onlyAbstention, setOnlyAbstention] = useState<boolean>(false);
  const [selectedCaseId, setSelectedCaseId] = useState<string>(FALLBACK_CASES[0].id);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const loadCases = useCallback(async () => {
    setErrorMsg(null);
    try {
      const res = await fetch(`${apiBase}/cases`);
      if (!res.ok) {
        throw new Error(`GET /cases failed (${res.status})`);
      }
      const data = (await res.json()) as CaseLibraryResponse;
      if (data.abstention_policy) {
        setPolicy(data.abstention_policy);
      }
      if (Array.isArray(data.cases) && data.cases.length > 0) {
        setCases(data.cases);
        setSelectedCaseId(data.cases[0].id);
      }
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Failed to load case library");
    }
  }, [apiBase]);

  useEffect(() => {
    void loadCases();
  }, [loadCases]);

  const visibleCases = useMemo(() => {
    if (!onlyAbstention) {
      return cases;
    }
    return cases.filter((c) => c.abstentionRecommended);
  }, [cases, onlyAbstention]);

  const activeCase = useMemo(
    () => visibleCases.find((c) => c.id === selectedCaseId) ?? visibleCases[0] ?? null,
    [visibleCases, selectedCaseId]
  );

  return (
    <section className="lr-cases" aria-label="Case Library">
      <header className="lr-toolbar">
        <div>
          <h2>Case Library</h2>
          <p className="lr-subtitle">
            Abstention policy: <strong>{policy}</strong> · Guided context and perturbation audits.
          </p>
        </div>
        <label className="lr-toggle">
          <input
            type="checkbox"
            checked={onlyAbstention}
            onChange={(e) => setOnlyAbstention(e.target.checked)}
          />
          Abstention drills only
        </label>
      </header>

      {errorMsg && (
        <div className="lr-alert" role="alert">
          {errorMsg}
        </div>
      )}

      <div className="lr-case-layout">
        <ul className="lr-case-list">
          {visibleCases.map((item) => (
            <li key={item.id}>
              <button
                type="button"
                aria-pressed={activeCase?.id === item.id}
                onClick={() => setSelectedCaseId(item.id)}
              >
                <span>{item.title}</span>
                <span className="lr-tier" data-tier={item.evidenceTier}>
                  {item.evidenceTier}
                </span>
              </button>
            </li>
          ))}
        </ul>

        {activeCase && (
          <article className="lr-card lr-case-detail" data-case-id={activeCase.id}>
            <header className="lr-card-header">
              <h3>{activeCase.title}</h3>
              <span className="lr-badge">
                {activeCase.abstentionRecommended ? "Abstention required" : "Causal audit"}
              </span>
            </header>
            <p className="lr-card-meta">
              Domain: <strong>{activeCase.domain}</strong> ·{" "}
              {activeCase.perturbationVerified
                ? "Perturbation verified"
                : "No perturbation evidence"}
            </p>
            <p>{activeCase.summary}</p>
            <div>
              <strong>Context checks</strong>
              <ul>
                {activeCase.contextChecks.map((check) => (
                  <li key={check}>{check}</li>
                ))}
              </ul>
            </div>
            <div>
              <strong>Guided questions</strong>
              <ul>
                {activeCase.guidedQuestions.map((q) => (
                  <li key={q}>{q}</li>
                ))}
              </ul>
            </div>
          </article>
        )}
      </div>
    </section>
  );
};
