import React, { useState } from "react";

export interface DatasetProvenance {
  source_type?: string;
  dataset_id?: string | null;
  dataset_name?: string | null;
  source_format?: string | null;
  payload_sha256?: string | null;
  loaded_observation_count?: number;
  observation_ids?: string[];
  entities?: string[];
  hydrated_at_utc?: string;
}

export interface IngestDelimitedResponse {
  status: string;
  dataset_id?: string | null;
  dataset_name?: string | null;
  format: string;
  observation_count: number;
  total_dataset_observations?: number;
  payload_sha256?: string;
  persisted_at_utc?: string;
  observations?: Array<Record<string, unknown>>;
}

export interface WorkspaceRunResponse {
  loaded_observation_count?: number;
  dataset_provenance?: DatasetProvenance;
  [key: string]: unknown;
}

const DEFAULT_SAMPLE_CSV = [
  "observation_id,entity,assay,measurement_level,direction,tissue",
  "obs_1,IL6,elisa,protein,up,peripheral_blood",
  "obs_2,TNF,elisa,protein,up,peripheral_blood",
].join("\n");

export function App(): React.JSX.Element {
  const [datasetId, setDatasetId] = useState<string>("ds_immune_001");
  const [datasetName, setDatasetName] = useState<string>("Immune Regulatory Cohort");
  const [delimiterFormat, setDelimiterFormat] = useState<"auto" | "csv" | "tsv">("auto");
  const [delimitedContent, setDelimitedContent] = useState<string>(DEFAULT_SAMPLE_CSV);
  const [ingestResult, setIngestResult] = useState<IngestDelimitedResponse | null>(null);
  const [runResult, setRunResult] = useState<WorkspaceRunResponse | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [isIngesting, setIsIngesting] = useState<boolean>(false);
  const [isRunning, setIsRunning] = useState<boolean>(false);

  async function handleFileSelected(event: React.ChangeEvent<HTMLInputElement>): Promise<void> {
    setErrorMessage(null);
    const file = event.target.files?.[0];
    if (!file) {
      return;
    }

    const lowerName = file.name.toLowerCase();
    if (lowerName.endsWith(".tsv") || lowerName.endsWith(".tab")) {
      setDelimiterFormat("tsv");
    } else if (lowerName.endsWith(".csv")) {
      setDelimiterFormat("csv");
    } else {
      setDelimiterFormat("auto");
    }

    if (!datasetId.trim()) {
      const baseStem = file.name.replace(/\.[^.]+$/, "").replace(/[^A-Za-z0-9_-]+/g, "_");
      if (baseStem) {
        setDatasetId(baseStem);
      }
    }

    const text = await file.text();
    setDelimitedContent(text);
  }

  async function handleIngestDelimited(event: React.FormEvent): Promise<void> {
    event.preventDefault();
    setErrorMessage(null);
    setIsIngesting(true);

    try {
      const response = await fetch("/v0.1/workspace/observations/ingest-delimited", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          dataset_id: datasetId.trim() || null,
          dataset_name: datasetName.trim() || null,
          format: delimiterFormat,
          content: delimitedContent,
        }),
      });

      const payload = await response.json();
      if (!response.ok) {
        const detail = typeof payload?.detail === "string" ? payload.detail : `HTTP ${response.status}`;
        throw new Error(detail);
      }

      setIngestResult(payload as IngestDelimitedResponse);
      if (typeof payload?.dataset_id === "string" && payload.dataset_id.trim()) {
        setDatasetId(payload.dataset_id.trim());
      }
    } catch (err) {
      setErrorMessage(err instanceof Error ? err.message : String(err));
    } finally {
      setIsIngesting(false);
    }
  }

  async function handleRunWithDataset(): Promise<void> {
    setErrorMessage(null);
    setIsRunning(true);

    try {
      const activeDatasetId = (ingestResult?.dataset_id || datasetId).trim() || null;
      const response = await fetch("/v0.1/workspace/runs", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          dataset_id: activeDatasetId,
          engine_input: {
            query_id: `q_${activeDatasetId || "workspace"}`,
            target: {
              entity: "IL6",
              axis: "inflammation_core_rules",
            },
            context: {
              organism: "Homo sapiens",
              tissue: "peripheral_blood",
              cell_type: "monocyte",
              condition: { state: "observed_cohort" },
            },
            observations: [],
          },
        }),
      });

      const payload = await response.json();
      if (!response.ok) {
        const detail = typeof payload?.detail === "string" ? payload.detail : `HTTP ${response.status}`;
        throw new Error(detail);
      }

      setRunResult(payload as WorkspaceRunResponse);
    } catch (err) {
      setErrorMessage(err instanceof Error ? err.message : String(err));
    } finally {
      setIsRunning(false);
    }
  }

  const provenance = runResult?.dataset_provenance;

  return (
    <main style={{ maxWidth: 960, margin: "2rem auto", padding: "0 1rem", fontFamily: "system-ui, sans-serif" }}>
      <h1>Immune Regulatory Atlas - Workspace</h1>

      <section style={{ border: "1px solid #d0d7de", borderRadius: 8, padding: "1rem", marginBottom: "1.5rem" }}>
        <h2>CSV / TSV Observation Ingestion</h2>
        <form onSubmit={handleIngestDelimited}>
          <div style={{ display: "flex", gap: "1rem", flexWrap: "wrap", marginBottom: "0.75rem" }}>
            <label>
              Dataset ID:{" "}
              <input
                type="text"
                value={datasetId}
                onChange={(e) => setDatasetId(e.target.value)}
                placeholder="ds_immune_001"
              />
            </label>
            <label>
              Dataset Name:{" "}
              <input
                type="text"
                value={datasetName}
                onChange={(e) => setDatasetName(e.target.value)}
                placeholder="Immune Regulatory Cohort"
              />
            </label>
            <label>
              Format:{" "}
              <select
                value={delimiterFormat}
                onChange={(e) => setDelimiterFormat(e.target.value as "auto" | "csv" | "tsv")}
              >
                <option value="auto">auto</option>
                <option value="csv">csv</option>
                <option value="tsv">tsv</option>
              </select>
            </label>
            <label>
              Upload File (.csv / .tsv):{" "}
              <input type="file" accept=".csv,.tsv,.tab,text/csv,text/tab-separated-values" onChange={handleFileSelected} />
            </label>
          </div>

          <div style={{ marginBottom: "0.75rem" }}>
            <textarea
              rows={8}
              style={{ width: "100%", fontFamily: "monospace" }}
              value={delimitedContent}
              onChange={(e) => setDelimitedContent(e.target.value)}
              aria-label="Delimited CSV or TSV observations"
            />
          </div>

          <div style={{ display: "flex", gap: "0.75rem" }}>
            <button type="submit" disabled={isIngesting}>
              {isIngesting ? "Ingesting..." : "Ingest & Persist Observations"}
            </button>
            <button type="button" onClick={handleRunWithDataset} disabled={isRunning}>
              {isRunning ? "Running Hypothesis..." : "Run Hypothesis With Dataset"}
            </button>
          </div>
        </form>

        {errorMessage && (
          <div role="alert" style={{ color: "#b42318", marginTop: "0.75rem" }}>
            Error: {errorMessage}
          </div>
        )}

        {ingestResult && (
          <div style={{ marginTop: "1rem", background: "#f6f8fa", padding: "0.75rem", borderRadius: 6 }}>
            <strong>Ingestion Status:</strong> {ingestResult.status} ({ingestResult.format.toUpperCase()}) |{" "}
            <strong>Ingested Rows:</strong> {ingestResult.observation_count} |{" "}
            <strong>Total Dataset Rows:</strong> {ingestResult.total_dataset_observations ?? ingestResult.observation_count}
          </div>
        )}
      </section>

      {runResult && (
        <section style={{ border: "1px solid #d0d7de", borderRadius: 8, padding: "1rem" }}>
          <h2>Run Provenance &amp; Loaded Observations</h2>
          <p>
            <strong>Loaded Observation Count:</strong>{" "}
            {runResult.loaded_observation_count ?? provenance?.loaded_observation_count ?? 0}
          </p>
          {provenance && (
            <ul>
              <li>
                <strong>Dataset ID:</strong> {provenance.dataset_id ?? "(none)"}
              </li>
              <li>
                <strong>Dataset Name:</strong> {provenance.dataset_name ?? "(none)"}
              </li>
              <li>
                <strong>Source Format:</strong> {provenance.source_format ?? "(none)"}
              </li>
              <li>
                <strong>Payload SHA-256:</strong> <code>{provenance.payload_sha256 ?? "(none)"}</code>
              </li>
              <li>
                <strong>Hydrated At (UTC):</strong> {provenance.hydrated_at_utc ?? "(none)"}
              </li>
              <li>
                <strong>Entities:</strong> {(provenance.entities ?? []).join(", ") || "(none)"}
              </li>
              <li>
                <strong>Observation IDs:</strong> {(provenance.observation_ids ?? []).join(", ") || "(none)"}
              </li>
            </ul>
          )}
        </section>
      )}
    </main>
  );
}

export default App;