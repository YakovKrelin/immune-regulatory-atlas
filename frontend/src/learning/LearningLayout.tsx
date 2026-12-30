import React from "react";
import "./learning.tokens.css";

export type EvidenceTier = "LOW" | "MODERATE" | "HIGH";
export type LearningLevel = "foundations" | "cross-axis" | "epistemic-audit";

export interface LearningNavItem {
  id: string;
  route: string;
  label: string;
  day: number;
}

export const LEARNING_NAV_ITEMS: readonly LearningNavItem[] = [
  { id: "student-path", route: "/learning/path", label: "Student Path", day: 92 },
  { id: "cell-atlas", route: "/learning/cells", label: "Cell Atlas", day: 93 },
  { id: "pathway-atlas", route: "/learning/pathways", label: "Pathway Atlas", day: 94 },
  { id: "cytokine-atlas", route: "/learning/cytokines", label: "Cytokine Atlas", day: 95 },
  { id: "case-library", route: "/learning/cases", label: "Case Library", day: 96 },
  { id: "visual-learning", route: "/learning/visuals", label: "Visual Learning", day: 97 },
  { id: "quiz-assessment", route: "/learning/quiz", label: "Quiz & Assessment", day: 98 },
  { id: "glossary", route: "/learning/glossary", label: "Glossary", day: 99 },
];

export interface LearningLayoutProps {
  activeRoute: string;
  activeLevel: LearningLevel;
  learnerId: string;
  children: React.ReactNode;
}

export const LearningLayout: React.FC<LearningLayoutProps> = ({
  activeRoute,
  activeLevel,
  learnerId,
  children,
}) => {
  return (
    <div className="learning-shell" data-baseline="main @ 6b04163">
      <header className="lr-header">
        <div>
          <p className="lr-eyebrow">Immune Regulatory Atlas · Phase 4</p>
          <h1 className="lr-title">Learning Environment</h1>
        </div>
        <div className="lr-meta">
          <span className="lr-badge lr-level" data-level={activeLevel}>
            Level: {activeLevel}
          </span>
          <span className="lr-learner">Learner: {learnerId}</span>
        </div>
      </header>

      <aside className="lr-guardrail" role="note">
        <strong>Epistemic Guardrail:</strong> Observational co-expression yields candidate
        mechanisms; causal claims require perturbation evidence, and high uncertainty triggers
        abstention.
      </aside>

      <div className="lr-body">
        <nav className="lr-nav" aria-label="Learning modules">
          <ul>
            {LEARNING_NAV_ITEMS.map((item) => {
              const isActive = item.route === activeRoute;
              return (
                <li key={item.id}>
                  <a
                    href={item.route}
                    aria-current={isActive ? "page" : undefined}
                    data-day={item.day}
                  >
                    {item.label}
                  </a>
                </li>
              );
            })}
          </ul>
        </nav>

        <main className="lr-main">{children}</main>
      </div>
    </div>
  );
};
