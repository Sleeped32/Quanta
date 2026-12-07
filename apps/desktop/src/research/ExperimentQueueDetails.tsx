import { Button } from "@quanta/desktop/ui";
import { invoke } from "@tauri-apps/api/core";
import { useEffect, useState } from "react";
import type { SearchMode } from "./SearchSpaceDetails";
import "./decisionInspector.css";

export type StudyKind = "walk_forward" | "component_ablation" | "execution_cost";
const studies: Record<StudyKind, { label: string; open: string }> = {
  walk_forward: { label: "Walk-forward", open: "Open walk-forward" },
  component_ablation: { label: "Component ablation", open: "Open ablation" },
  execution_cost: { label: "Execution-cost sensitivity", open: "Open cost study" },
};

export type ExperimentJob = {
  id: number;
  state: "queued" | "running" | "cancelling" | "complete" | "failed" | "cancelled" | "interrupted";
  engine: "reference" | "fast" | null;
  strategy: string | null;
  workflow: StudyKind | null;
  resultId: string | null;
  failureReason: "wall_time" | "worker_start" | "search_planner" | "cancelled_after_grace" | null;
  wallSeconds: number;
  addressSpaceMib: number;
  retryOf: number | null;
  checkpointAvailable: boolean;
  recovery: "pending" | "checkpoint" | "replay" | null;
  datasetId: string | null;
  batchId: number | null;
  batchKind: "dataset" | "grid" | "random" | "optuna" | null;
  searchSeed: number | null;
  searchTrials: number | null;
  searchValue: number | null;
  searchDrawdown: number | null;
  searchWorstWindowReturn: number | null;
  searchMode: SearchMode | null;
  trialParameters: Record<string, number> | null;
  progress: {
    phase: "preparing" | "replaying" | "analyzing" | "saving";
    total: number; processed: number; fills: number;
    markMs: number | null; equity: string | null; quoteAsset: string | null;
  } | null;
};

const labels: Record<ExperimentJob["state"], string> = {
  queued: "Queued", running: "Running", cancelling: "Cancelling", complete: "Complete",
  failed: "Failed", cancelled: "Cancelled", interrupted: "Interrupted",
};
const strategyLabels: Record<string, string> = {
  "close-mean": "Close versus moving average", "buy-hold": "Buy and hold",
  structured: "Structured", programmatic: "Programmatic",
};
const batchLabels = { dataset: "Batch", grid: "Grid", random: "Random", optuna: "Optuna" };
const objectiveLabels: Record<SearchMode, string> = {
  net_return: "Maximize net return",
  return_drawdown: "Maximize return · Minimize drawdown",
  worst_window_return: "Maximize worst-third return",
};
const percent = (value: number) => value.toLocaleString(undefined, { style: "percent", maximumFractionDigits: 4 });
const phaseLabels = { preparing: "Preparing inputs", replaying: "Replaying bars",
  analyzing: "Calculating analytics", saving: "Saving result" };

export function ExperimentQueueDetails({ jobs, onOpen, onOpenStudy, onCancel, onRetry, onRecover, initiallyOpen }: {
  initiallyOpen?: boolean;
  jobs: ExperimentJob[]; onOpen: (id: string) => void; onOpenStudy: (kind: StudyKind, id: string) => void; onCancel: (id: number) => void; onRetry: (id: number) => void; onRecover: (id: number) => void;
}) {
  const pending = jobs.filter(job => job.state === "queued").length;
  const active = jobs.filter(job => job.state === "running" || job.state === "cancelling").length;
  const [limit, setLimit] = useState<number>();
  const [limitStatus, setLimitStatus] = useState("");
  const [saving, setSaving] = useState(false);
  useEffect(() => {
    let current = true;
    void invoke<number>("experiment_worker_limit").then(value => {
      if (current) setLimit(value);
    }, () => { if (current) setLimitStatus("Worker limit unavailable."); });
    return () => { current = false; };
  }, []);
  async function save(newLimit: number) {
    setSaving(true);
    setLimitStatus("");
    try {
      setLimit(await invoke<number>("experiment_worker_limit", { limit: newLimit }));
    } catch {
      setLimitStatus("Could not save the worker limit.");
    } finally {
      setSaving(false);
    }
  }
  return <details className="decision-inspector" open={initiallyOpen}>
    <summary>Experiment queue{active ? ` · ${active} active` : ""}{pending ? ` · ${pending} queued` : ""}</summary>
    {limit !== undefined && <label>Worker slots <select value={limit} disabled={saving}
      onChange={event => void save(Number(event.currentTarget.value))}>
      <option value={1}>1</option><option value={2}>2</option>
    </select></label>}
    {limitStatus && <p role="status">{limitStatus}</p>}
    {jobs.length === 0 ? <p>No queued or recent experiments.</p> : <div className="decision-inspector__table">
      <table aria-label="Experiment jobs">
        <thead><tr><th scope="col">Job</th><th scope="col">Strategy</th><th scope="col">Engine</th>
          <th scope="col">State</th><th scope="col">Budget</th><th scope="col">Action</th></tr></thead>
        <tbody>{jobs.map(job => <tr key={job.id}>
          <th scope="row">{job.id}{job.batchId !== null && <div>{job.batchKind ? batchLabels[job.batchKind] : "Batch"} {job.batchId}</div>}
            {job.searchSeed !== null && <div>Seed {job.searchSeed}</div>}
            {job.searchTrials !== null && <div>{job.searchTrials} trials{job.searchMode && <div>{objectiveLabels[job.searchMode]}</div>}</div>}
            {job.retryOf !== null && <div>{job.recovery ? "Recovery of" : "Retry of"} {job.retryOf}</div>}</th>
          <td>{job.workflow && <div>{studies[job.workflow].label}</div>}
            {job.strategy ? strategyLabels[job.strategy] : "Unavailable"}
            {job.datasetId && <div><code title={job.datasetId}>{job.datasetId.slice(0, 10)}</code></div>}
            {job.trialParameters && <div>{Object.entries(job.trialParameters)
              .map(([key, value]) => `${key.replace(/_/g, " ")} ${value}`).join(" · ")}</div>}
            {job.searchValue !== null && <div>Net return {percent(job.searchValue)}</div>}
            {job.searchDrawdown !== null && <div>Maximum drawdown {percent(job.searchDrawdown)}</div>}
            {job.searchMode === "worst_window_return" && job.state === "complete" && <div>Worst-third return {
              job.searchWorstWindowReturn === null ? "Unavailable" : percent(job.searchWorstWindowReturn)
            }</div>}</td>
          <td>{job.engine === "fast" ? "Fast replay" : "Reference"}</td>
          <td>{job.failureReason === "wall_time" ? "Time limit exceeded"
            : job.failureReason === "worker_start" ? "Could not start worker"
            : job.failureReason === "search_planner" ? "Could not select candidate" : labels[job.state]}
            {job.checkpointAvailable && job.state !== "complete" && <div>Publication checkpoint available</div>}
            {job.recovery === "checkpoint" && <div>Recovered from checkpoint</div>}
            {job.recovery === "replay" && <div>Recovered by replaying</div>}
            {job.progress && <div>
              <div>{job.workflow && job.progress.phase === "replaying" ? "Running study replays" : phaseLabels[job.progress.phase]}</div>
              {job.progress.total > 0 && <>
                <progress aria-label={`Replay progress for experiment ${job.id}`}
                  max={job.progress.total} value={job.progress.processed} style={{ width: "8rem", maxWidth: "100%" }} />
                <div>{job.progress.processed.toLocaleString()} / {job.progress.total.toLocaleString()} {job.workflow ? "replays" : "bars"}</div>
              </>}
              {job.progress.equity !== null && <div>
                {job.progress.fills.toLocaleString()} fills · Equity {job.progress.equity} {job.progress.quoteAsset}
              </div>}
              {job.progress.markMs !== null && <time dateTime={new Date(job.progress.markMs).toISOString()}>
                {new Date(job.progress.markMs).toISOString()}
              </time>}
            </div>}
          </td>
          <td>{job.wallSeconds} s · {job.addressSpaceMib} MiB</td>
          <td>{job.resultId && <Button onClick={() => job.resultId
            && (job.workflow ? onOpenStudy(job.workflow, job.resultId) : onOpen(job.resultId))}>
            {job.workflow ? studies[job.workflow].open : "Open result"}
          </Button>}
            {(job.batchKind !== "optuna" || job.trialParameters)
              && (["failed", "cancelled"] as const).some(state => state === job.state) && <Button
              aria-label={`Retry experiment ${job.id}`} onClick={() => onRetry(job.id)}>Retry</Button>}
            {(job.batchKind !== "optuna" || job.trialParameters) && job.state === "interrupted" && <Button
              aria-label={`Recover experiment ${job.id}`} onClick={() => onRecover(job.id)}>Recover</Button>}
            {(job.state === "queued" || job.state === "running") && <Button
              aria-label={`Cancel experiment ${job.id}`} onClick={() => onCancel(job.id)}>Cancel</Button>}</td>
        </tr>)}</tbody>
      </table>
    </div>}
  </details>;
}
