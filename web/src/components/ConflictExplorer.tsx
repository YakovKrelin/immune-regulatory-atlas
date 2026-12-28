export interface ConflictRecord {
  conflictId: string;
  runId: string;
  severity: "LOW" | "MEDIUM" | "HIGH";
  summary: string;
  resolved: boolean;
}

export interface ConflictResolutionPayload {
  run_id: string;
  conflict_id: string;
  status_tag: "resolved" | "deferred" | "accepted_risk";
  note: string;
}

export function buildConflictResolutionPayload(
  runId: string,
  conflictId: string,
  statusTag: ConflictResolutionPayload["status_tag"],
  note: string
): ConflictResolutionPayload {
  return {
    run_id: runId,
    conflict_id: conflictId,
    status_tag: statusTag,
    note: note.trim(),
  };
}

export function filterUnresolvedConflicts(records: ConflictRecord[]): ConflictRecord[] {
  return records.filter((item) => !item.resolved);
}
