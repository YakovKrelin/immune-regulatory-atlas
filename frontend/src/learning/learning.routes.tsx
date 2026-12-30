import React from "react";
import { LearningLayout, type LearningLevel } from "./LearningLayout";
import { StudentPath } from "./modules/StudentPath/StudentPath";
import { CellAtlas } from "./modules/CellAtlas/CellAtlas";
import { PathwayAtlas } from "./modules/PathwayAtlas/PathwayAtlas";
import { CytokineAtlas } from "./modules/CytokineAtlas/CytokineAtlas";
import { CaseLibrary } from "./modules/CaseLibrary/CaseLibrary";
import { VisualLearning } from "./modules/VisualLearning/VisualLearning";
import { QuizAssessment } from "./modules/QuizAssessment/QuizAssessment";
import { Glossary } from "./modules/Glossary/Glossary";

export interface LearningRouteConfig {
  id: string;
  path: string;
  title: string;
  day: number;
  level: LearningLevel;
}

export const LEARNING_ROUTE_CONFIGS: readonly LearningRouteConfig[] = [
  {
    id: "student-path",
    path: "/learning/path",
    title: "Student Path",
    day: 92,
    level: "foundations",
  },
  {
    id: "cell-atlas",
    path: "/learning/cells",
    title: "Cell Atlas",
    day: 93,
    level: "foundations",
  },
  {
    id: "pathway-atlas",
    path: "/learning/pathways",
    title: "Pathway Atlas",
    day: 94,
    level: "cross-axis",
  },
  {
    id: "cytokine-atlas",
    path: "/learning/cytokines",
    title: "Cytokine Atlas",
    day: 95,
    level: "cross-axis",
  },
  {
    id: "case-library",
    path: "/learning/cases",
    title: "Case Library",
    day: 96,
    level: "epistemic-audit",
  },
  {
    id: "visual-learning",
    path: "/learning/visuals",
    title: "Visual Learning",
    day: 97,
    level: "epistemic-audit",
  },
  {
    id: "quiz-assessment",
    path: "/learning/quiz",
    title: "Quiz & Assessment",
    day: 98,
    level: "epistemic-audit",
  },
  {
    id: "glossary",
    path: "/learning/glossary",
    title: "Glossary",
    day: 99,
    level: "foundations",
  },
];

function normalizeRoute(route: string): string {
  const trimmed = route.trim().replace(/\/+$/, "");
  return trimmed.length === 0 ? "/learning" : trimmed;
}

export function resolveLearningRoute(route: string): LearningRouteConfig {
  const normalized = normalizeRoute(route);
  return (
    LEARNING_ROUTE_CONFIGS.find((cfg) => cfg.path === normalized) ??
    LEARNING_ROUTE_CONFIGS[0]
  );
}

export interface LearningRouteViewProps {
  route?: string;
  learnerId?: string;
  apiBase?: string;
}

export const LearningRouteView: React.FC<LearningRouteViewProps> = ({
  route = "/learning/path",
  learnerId = "default-learner",
  apiBase = "/api/v1/learning",
}) => {
  const normalized = normalizeRoute(route);
  const config = resolveLearningRoute(normalized);

  let content: React.ReactNode;
  switch (normalized) {
    case "/learning/cells":
      content = <CellAtlas apiBase={apiBase} />;
      break;
    case "/learning/pathways":
      content = <PathwayAtlas apiBase={apiBase} />;
      break;
    case "/learning/cytokines":
      content = <CytokineAtlas apiBase={apiBase} />;
      break;
    case "/learning/cases":
      content = <CaseLibrary apiBase={apiBase} />;
      break;
    case "/learning/visuals":
      content = <VisualLearning apiBase={apiBase} />;
      break;
    case "/learning/quiz":
      content = <QuizAssessment learnerId={learnerId} apiBase={apiBase} />;
      break;
    case "/learning/glossary":
      content = <Glossary learnerId={learnerId} apiBase={apiBase} />;
      break;
    case "/learning":
    case "/learning/path":
    default:
      content = <StudentPath learnerId={learnerId} apiBase={apiBase} />;
      break;
  }

  return (
    <LearningLayout
      activeRoute={config.path}
      activeLevel={config.level}
      learnerId={learnerId}
    >
      {content}
    </LearningLayout>
  );
};

export interface LearningRouteDescriptor {
  path: string;
  element: React.ReactElement;
}

export const learningRoutes: LearningRouteDescriptor[] = [
  { path: "/learning", element: <LearningRouteView route="/learning/path" /> },
  ...LEARNING_ROUTE_CONFIGS.map((cfg) => ({
    path: cfg.path,
    element: <LearningRouteView route={cfg.path} />,
  })),
];
