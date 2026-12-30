import React, { useCallback, useEffect, useMemo, useState } from "react";
import type { LearningLevel } from "../../LearningLayout";
import type {
  LearningModuleItem,
  LearningProgressRecord,
  PathsResponse,
  ProgressStatus,
} from "./types";

export interface StudentPathProps {
  learnerId?: string;
  apiBase?: string;
}

const DEFAULT_MODULES: LearningModuleItem[] = [
  {
    id: "student-path",
    route: "/learning/path",
    day: 92,
    title: "Student Path & Evidence Tiers",
    level: "foundations",
    evidenceTier: "HIGH",
    requiresPerturbation: false,
    prerequisites: [],
  },
  {
    id: "cell-atlas",
    route: "/learning/cells",
    day: 93,
    title: "Cell Atlas & Lineage Markers",
    level: "foundations",
    evidenceTier: "MODERATE",
    requiresPerturbation: false,
    prerequisites: ["student-path"],
  },
  {
    id: "pathway-atlas",
    route: "/learning/pathways",
    day: 94,
    title: "Pathway Atlas & Cross-Axis Links",
    level: "cross-axis",
    evidenceTier: "MODERATE",
    requiresPerturbation: true,
    prerequisites: ["cell-atlas"],
  },
  {
    id: "cytokine-atlas",
    route: "/learning/cytokines",
    day: 95,
    title: "Cytokine Atlas & Receptor Effects",
    level: "cross-axis",
    evidenceTier: "HIGH",
    requiresPerturbation: true,
    prerequisites: ["pathway-atlas"],
  },
  {
    id: "case-library",
    route: "/learning/cases",
    day: 96,
    title: "Case Library & Abstention Drills",
    level: "epistemic-audit",
    evidenceTier: "LOW",
    requiresPerturbation: true,
    prerequisites: ["cytokine-atlas"],
  },
];

function clampPct(value: number): number {
  if (Number.isNaN(value)) {
    return 0;
  }
  return Math.max(0, Math.min(100, value));
}

export const StudentPath: React.FC<StudentPathProps> = ({
  learnerId = "default-learner",
  apiBase = "/api/v1/learning",
}) => {
  const [levels, setLevels] = useState<LearningLevel[]>([
    "foundations",
    "cross-axis",
    "epistemic-audit",
  ]);
  const [modules, setModules] = useState<LearningModuleItem[]>(DEFAULT_MODULES);
  const [progressMap, setProgressMap] = useState<Record<string, LearningProgressRecord>>({});
  const [selectedLevel, setSelectedLevel] = useState<LearningLevel | "all">("all");
  const [savingId, setSavingId] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const loadPaths = useCallback(async () => {
    setErrorMsg(null);
    try {
      const res = await fetch(
        `${apiBase}/paths?learner_id=${encodeURIComponent(learnerId)}`
      );
      if (!res.ok) {
        throw new Error(`GET /paths failed (${res.status})`);
      }
      const data = (await res.json()) as PathsResponse;
      if (Array.isArray(data.levels) && data.levels.length > 0) {
        setLevels(data.levels);
      }
      if (Array.isArray(data.modules) && data.modules.length > 0) {
        setModules(data.modules);
      }
      const nextMap: Record<string, LearningProgressRecord> = {};
      for (const rec of data.progress ?? []) {
        nextMap[rec.module_id] = rec;
      }
      setProgressMap(nextMap);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Failed to load learning paths");
    }
  }, [apiBase, learnerId]);

  useEffect(() => {
    void loadPaths();
  }, [loadPaths]);

  const handleProgressUpdate = async (
    moduleId: string,
    status: ProgressStatus,
    completionPct: number
  ) => {
    const clamped = clampPct(completionPct);
    setSavingId(moduleId);
    setErrorMsg(null);
    try {
      const res = await fetch(`${apiBase}/paths/progress`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          learner_id: learnerId,
          module_id: moduleId,
          status,
          completion_pct: clamped,
        }),
      });
      if (!res.ok) {
        throw new Error(`POST /paths/progress failed (${res.status})`);
      }
      const updated = (await res.json()) as LearningProgressRecord;
      setProgressMap((prev) => ({ ...prev, [moduleId]: updated }));
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Failed to update progress");
    } finally {
      setSavingId(null);
    }
  };

  const visibleModules = useMemo(() => {
    if (selectedLevel === "all") {
      return modules;
    }
    return modules.filter((m) => m.level === selectedLevel);
  }, [modules, selectedLevel]);

  return (
    <section className="lr-student-path" aria-label="Student Path">
      <div className="lr-toolbar">
        <h2>Student Path Progression</h2>
        <div className="lr-level-filters" role="group" aria-label="Filter by level">
          <button
            type="button"
            aria-pressed={selectedLevel === "all"}
            onClick={() => setSelectedLevel("all")}
          >
            All levels
          </button>
          {levels.map((lvl) => (
            <button
              key={lvl}
              type="button"
              aria-pressed={selectedLevel === lvl}
              onClick={() => setSelectedLevel(lvl)}
            >
              {lvl}
            </button>
          ))}
        </div>
      </div>

      {errorMsg && (
        <div className="lr-alert" role="alert">
          {errorMsg}
        </div>
      )}

      <div className="lr-module-grid">
        {visibleModules.map((mod) => {
          const rec = progressMap[mod.id];
          const pct = clampPct(rec?.completion_pct ?? 0);
          const status: ProgressStatus = rec?.status ?? "not_started";
          const unmetPrereqs = mod.prerequisites.filter(
            (prereq) => progressMap[prereq]?.status !== "completed"
          );

          return (
            <article key={mod.id} className="lr-card" data-module-id={mod.id}>
              <header className="lr-card-header">
                <h3>{mod.title}</h3>
                <span className="lr-tier" data-tier={mod.evidenceTier}>
                  {mod.evidenceTier}
                </span>
              </header>

              <p className="lr-card-meta">
                Level: <strong>{mod.level}</strong> · Day {mod.day} ·{" "}
                {mod.requiresPerturbation
                  ? "Perturbation required for causal claims"
                  : "Foundational / observational gate"}
              </p>

              <p className="lr-prereqs">
                {unmetPrereqs.length === 0
                  ? "Prerequisites satisfied"
                  : `Pending prerequisites: ${unmetPrereqs.join(", ")}`}
              </p>

              <div className="lr-progress-row">
                <span>
                  Status: {status} ({pct.toFixed(0)}%)
                </span>
                <div className="lr-actions">
                  <button
                    type="button"
                    disabled={savingId === mod.id}
                    onClick={() => void handleProgressUpdate(mod.id, "in_progress", 50)}
                  >
                    Mark 50%
                  </button>
                  <button
                    type="button"
                    disabled={savingId === mod.id}
                    onClick={() => void handleProgressUpdate(mod.id, "completed", 100)}
                  >
                    Complete
                  </button>
                </div>
              </div>
            </article>
          );
        })}
      </div>
    </section>
  );
};
