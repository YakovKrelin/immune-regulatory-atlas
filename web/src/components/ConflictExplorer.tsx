export type ConflictSeverity = "LOW" | "MEDIUM" | "HIGH";
export type ConflictStatusTag = "resolved" | "deferred" | "accepted_risk";

export interface ConflictRecord {
  conflictId: string;
  runId: string;
  severity: ConflictSeverity;
  summary: string;
  resolved: boolean;
}

export interface ConflictResolutionPayload {
  run_id: string;
  conflict_id: string;
  status_tag: ConflictStatusTag;
  note: string;
}

export interface ConflictSummaryCounts {
  total: number;
  unresolved: number;
  resolved: number;
  by_severity: Record<ConflictSeverity, number>;
}

const SEVERITY_RANK: Record<ConflictSeverity, number> = {
  HIGH: 0,
  MEDIUM: 1,
  LOW: 2,
};

export function buildConflictResolutionPayload(
  runId: string,
  conflictId: string,
  statusTag: ConflictStatusTag,
  note: string
): ConflictResolutionPayload {
  return {
    run_id: runId.trim(),
    conflict_id: conflictId.trim(),
    status_tag: statusTag,
    note: note.trim(),
  };
}

export function filterUnresolvedConflicts(records: ConflictRecord[]): ConflictRecord[] {
  return records
    .filter((item) => !item.resolved)
    .slice()
    .sort((a, b) => {
      const rankDiff = SEVERITY_RANK[a.severity] - SEVERITY_RANK[b.severity];
      if (rankDiff !== 0) {
        return rankDiff;
      }
      return a.conflictId.localeCompare(b.conflictId);
    });
}

export function summarizeConflicts(records: ConflictRecord[]): ConflictSummaryCounts {
  const bySeverity: Record<ConflictSeverity, number> = {
    HIGH: 0,
    MEDIUM: 0,
    LOW: 0,
  };
  let resolved = 0;

  for (const item of records) {
    bySeverity[item.severity] += 1;
    if (item.resolved) {
      resolved += 1;
    }
  }

  return {
    total: records.length,
    unresolved: records.length - resolved,
    resolved,
    by_severity: bySeverity,
  };
}
