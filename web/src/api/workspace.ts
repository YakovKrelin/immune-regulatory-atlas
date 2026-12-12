export interface WorkspaceHealth {
  status: string;
  db_path: string;
  contexts_count: number;
  uploads_count: number;
  runs_count: number;
}

export interface WorkspaceContext {
  context_id: string;
  name: string;
  payload: Record<string, unknown>;
  created_at: string;
  updated_at: string;
}

export interface WorkspaceUpload {
  upload_id: string;
  filename: string;
  content_sha256: string;
  row_count: number;
  payload: Record<string, unknown>;
  created_at: string;
}

export interface WorkspaceRunSummary {
  run_id: string;
  context_id: string | null;
  upload_id: string | null;
  input_hash: string;
  output_hash: string;
  explanation_hash: string | null;
  rules_bundle_hash: string | null;
  created_at: string;
}

export interface WorkspaceRunDetail extends WorkspaceRunSummary {
  request: Record<string, unknown>;
  response: {
    markdown?: string;
    used_llm?: boolean;
    validation_passed?: boolean;
    violations?: string[];
    engine_output?: Record<string, unknown>;
  };
}

export interface WorkspaceAnnotation {
  annotation_id: string;
  run_id: string;
  target_key: string;
  status_tag: string;
  note: string;
  created_at: string;
  updated_at: string;
}

async function apiRequest<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(path, {
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers ?? {}),
    },
    ...init,
  });

  if (!response.ok) {
    let detail = response.statusText;
    try {
      const errJson = await response.json();
      detail = typeof errJson.detail === "string" ? errJson.detail : JSON.stringify(errJson);
    } catch {
      // Keep statusText fallback when body is not JSON.
    }
    throw new Error(`HTTP ${response.status}: ${detail}`);
  }

  return (await response.json()) as T;
}

export const workspaceApi = {
  getHealth(): Promise<WorkspaceHealth> {
    return apiRequest<WorkspaceHealth>("/v0.1/workspace/health");
  },

  listContexts(): Promise<{ contexts: WorkspaceContext[] }> {
    return apiRequest<{ contexts: WorkspaceContext[] }>("/v0.1/workspace/contexts");
  },

  createContext(name: string, payload: Record<string, unknown>): Promise<WorkspaceContext> {
    return apiRequest<WorkspaceContext>("/v0.1/workspace/contexts", {
      method: "POST",
      body: JSON.stringify({ name, payload }),
    });
  },

  listUploads(): Promise<{ uploads: WorkspaceUpload[] }> {
    return apiRequest<{ uploads: WorkspaceUpload[] }>("/v0.1/workspace/uploads");
  },

  createUpload(
    filename: string,
    records: Array<Record<string, unknown>>,
    metadata: Record<string, unknown> = {}
  ): Promise<WorkspaceUpload> {
    return apiRequest<WorkspaceUpload>("/v0.1/workspace/uploads", {
      method: "POST",
      body: JSON.stringify({ filename, records, metadata }),
    });
  },

  listRuns(): Promise<{ runs: WorkspaceRunSummary[] }> {
    return apiRequest<{ runs: WorkspaceRunSummary[] }>("/v0.1/workspace/runs");
  },

  getRun(runId: string): Promise<WorkspaceRunDetail> {
    return apiRequest<WorkspaceRunDetail>(`/v0.1/workspace/runs/${encodeURIComponent(runId)}`);
  },

  createRun(input: {
    engine_input: Record<string, unknown>;
    context_id?: string | null;
    upload_id?: string | null;
    max_bullets_per_section?: number;
    strict_postprocess?: boolean;
  }): Promise<WorkspaceRunDetail> {
    return apiRequest<WorkspaceRunDetail>("/v0.1/workspace/runs", {
      method: "POST",
      body: JSON.stringify({
        max_bullets_per_section: 5,
        strict_postprocess: false,
        ...input,
      }),
    });
  },

  listAnnotations(runId?: string): Promise<{ annotations: WorkspaceAnnotation[] }> {
    const query = runId ? `?run_id=${encodeURIComponent(runId)}` : "";
    return apiRequest<{ annotations: WorkspaceAnnotation[] }>(`/v0.1/workspace/annotations${query}`);
  },

  createAnnotation(input: {
    run_id: string;
    target_key: string;
    note: string;
    status_tag?: string;
  }): Promise<WorkspaceAnnotation> {
    return apiRequest<WorkspaceAnnotation>("/v0.1/workspace/annotations", {
      method: "POST",
      body: JSON.stringify({
        status_tag: "reviewed",
        ...input,
      }),
    });
  },

  listFixtures(): Promise<{ fixtures: string[] }> {
    return apiRequest<{ fixtures: string[] }>("/v0.1/hypothesis-engine/fixtures");
  },

  loadFixture(path: string): Promise<Record<string, unknown>> {
    return apiRequest<Record<string, unknown>>(
      `/v0.1/hypothesis-engine/fixtures/load?path=${encodeURIComponent(path)}`
    );
  },
};