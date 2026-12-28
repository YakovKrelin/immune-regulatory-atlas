export type ResolutionPolicy =
  | "KEEP_FLAGGED"
  | "DROP_CONFLICTING"
  | "PREFER_HIGHER_SCORE"
  | "ABSTAIN";

export interface PlannerConflictCandidate {
  conflictId: string;
  axisId: string;
  severity: "LOW" | "MEDIUM" | "HIGH";
  scoreDelta: number;
  resolved: boolean;
}

export interface ExperimentPlanRequest {
  runId: string;
  contextId?: string | null;
  unresolvedConflictIds: string[];
  policy: ResolutionPolicy;
  maxArms?: number;
}

export interface ExperimentPlanPayload {
  run_id: string;
  context_id: string | null;
  conflict_ids: string[];
  resolution_policy: ResolutionPolicy;
  max_arms: number;
  should_abstain: boolean;
}

export function buildExperimentPlannerPayload(
  req: ExperimentPlanRequest
): ExperimentPlanPayload {
  const normalizedIds = Array.from(
    new Set(req.unresolvedConflictIds.map((id) => id.trim()).filter(Boolean))
  ).sort();
  const maxArms = Math.max(1, req.maxArms ?? 4);
  const shouldAbstain =
    req.policy === "ABSTAIN" && normalizedIds.length > 0;

  return {
    run_id: req.runId.trim(),
    context_id: req.contextId ? req.contextId.trim() : null,
    conflict_ids: normalizedIds,
    resolution_policy: req.policy,
    max_arms: maxArms,
    should_abstain: shouldAbstain,
  };
}

export function selectPlannerConflictIds(
  candidates: PlannerConflictCandidate[],
  policy: ResolutionPolicy
): string[] {
  const unresolved = candidates.filter((item) => !item.resolved);
  if (unresolved.length === 0) {
    return [];
  }
  if (policy === "DROP_CONFLICTING") {
    return [];
  }
  if (policy === "PREFER_HIGHER_SCORE") {
    return unresolved
      .filter((item) => item.scoreDelta <= 0)
      .map((item) => item.conflictId)
      .sort();
  }
  return unresolved.map((item) => item.conflictId).sort();
}
