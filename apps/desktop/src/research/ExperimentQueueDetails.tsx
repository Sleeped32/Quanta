import { Button } from "@quanta/desktop/ui";
import "./decisionInspector.css";

export type ExperimentJob = {
  id: number;
  state: "queued" | "running" | "cancelling" | "complete" | "failed" | "cancelled" | "interrupted";
  engine: "reference" | "fast" | null;
  strategy: string | null;
  resultId: string | null;
};

const labels: Record<ExperimentJob["state"], string> = {
  queued: "Queued", running: "Running", cancelling: "Cancelling", complete: "Complete",
  failed: "Failed", cancelled: "Cancelled", interrupted: "Interrupted",
};
const strategyLabels: Record<string, string> = {
  "close-mean": "Close versus moving average", "buy-hold": "Buy and hold",
  structured: "Structured", programmatic: "Programmatic",
};

export function ExperimentQueueDetails({ jobs, onOpen, onCancel }: {
  jobs: ExperimentJob[]; onOpen: (id: string) => void; onCancel: (id: number) => void;
}) {
  const pending = jobs.filter(job => job.state === "queued").length;
  const active = jobs.filter(job => job.state === "running" || job.state === "cancelling").length;
  return <details className="decision-inspector">
    <summary>Experiment queue{active ? ` · ${active} active` : ""}{pending ? ` · ${pending} queued` : ""}</summary>
    {jobs.length === 0 ? <p>No queued or recent experiments.</p> : <div className="decision-inspector__table">
      <table aria-label="Experiment jobs">
        <thead><tr><th scope="col">Job</th><th scope="col">Strategy</th><th scope="col">Engine</th>
          <th scope="col">State</th><th scope="col">Action</th></tr></thead>
        <tbody>{jobs.map(job => <tr key={job.id}>
          <th scope="row">{job.id}</th>
          <td>{job.strategy ? strategyLabels[job.strategy] : "Unavailable"}</td>
          <td>{job.engine === "fast" ? "Fast replay" : "Reference"}</td>
          <td>{labels[job.state]}</td>
          <td>{job.resultId && <Button onClick={() => job.resultId && onOpen(job.resultId)}>Open result</Button>}
            {(job.state === "queued" || job.state === "running") && <Button
              aria-label={`Cancel experiment ${job.id}`} onClick={() => onCancel(job.id)}>Cancel</Button>}</td>
        </tr>)}</tbody>
      </table>
    </div>}
  </details>;
}
