export interface ExperimentPlanRequest {
  runId: string;
  contextId?: string | null;
  unresolvedConflictIds: string[];
  policy: "KEEP_FLAGGED" | "DROP_CONFLICTING" | "PREFER_HIGHER_SCORE" | "ABSTAIN";
}

export function buildExperimentPlannerPayload(req: ExperimentPlanRequest) {
  return {
    run_id: req.runId,
    context_id: req.contextId ?? null,
    conflict_ids: [...req.unresolvedConflictIds],
    resolution_policy: req.policy,
  };
}
