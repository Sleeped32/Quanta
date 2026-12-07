import { invoke } from "@tauri-apps/api/core";
import { Button } from "@quanta/desktop/ui";
import { useState } from "react";
import { ExperimentQueueDetails, type ExperimentJob, type StudyKind } from "./ExperimentQueueDetails";
import { ExperimentLineageDetails } from "./ExperimentLineageDetails";
import { ExperimentTemplates } from "./ExperimentTemplates";

export function ResearchCommandCentre({ jobs, error, onConfigure, onOpen, onOpenStudy }: {
  jobs: ExperimentJob[];
  error: string;
  onConfigure: () => void;
  onOpen: (id: string) => void;
  onOpenStudy: (kind: StudyKind, id: string) => void;
}) {
  const [message, setMessage] = useState("");
  const queued = jobs.filter(job => job.state === "queued").length;
  const active = jobs.filter(job => job.state === "running" || job.state === "cancelling").length;
  const complete = jobs.filter(job => job.state === "complete").length;
  const incomplete = jobs.filter(job => job.state === "failed" || job.state === "interrupted").length;

  async function cancel(id: number) {
    setMessage("");
    try {
      await invoke("cancel_experiment", { id });
      setMessage(`Cancellation requested for job ${id}.`);
    } catch {
      setMessage("Could not cancel the experiment.");
    }
  }

  async function retry(id: number, recover = false) {
    setMessage("");
    try {
      const queued = await invoke<number>(recover ? "recover_experiment" : "retry_experiment", { id });
      setMessage(`Experiment ${queued} queued as a ${recover ? "recovery" : "retry"}.`);
    } catch (reason) {
      setMessage(typeof reason === "string" ? reason : "Could not queue an experiment restart.");
    }
  }

  return <section aria-label="Research command centre">
    <Button tone="primary" onClick={onConfigure}>Configure experiment</Button>
    <p aria-label="Recent experiment status">
      {active} active · {queued} queued · {complete} completed · {incomplete} failed or interrupted
    </p>
    {(error || message) && <p role="status">{error || message}</p>}
    <ExperimentQueueDetails jobs={jobs} onOpen={onOpen} onOpenStudy={onOpenStudy}
      onCancel={id => void cancel(id)} onRetry={id => void retry(id)} onRecover={id => void retry(id, true)} initiallyOpen />
    <ExperimentTemplates jobs={jobs} datasetId="" />
    <ExperimentLineageDetails jobs={jobs} onOpen={onOpen} onOpenStudy={onOpenStudy} />
  </section>;
}
