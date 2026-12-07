import { invoke, isTauri } from "@tauri-apps/api/core";
import { useEffect, useState } from "react";
import { Button, Panel, StatusMessage } from "@quanta/desktop/ui";

type State = "queued" | "running" | "succeeded" | "failed" | "cancelled" | "interrupted";
type Job = { id: number; state: State; result: number | null };

const status: Record<State, string> = {
  queued: "Queued", running: "Running", succeeded: "Succeeded", failed: "Failed",
  cancelled: "Cancelled", interrupted: "Interrupted",
};

export function JobsPanel() {
  const [jobs, setJobs] = useState<Job[]>();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [unavailable, setUnavailable] = useState(false);
  const native = isTauri();

  useEffect(() => {
    if (!native) return;
    let disposed = false;
    let timer: ReturnType<typeof setTimeout>;
    async function refresh() {
      try {
        const rows = await invoke<Job[]>("list_jobs");
        if (!disposed) { setJobs(rows); setUnavailable(false); }
      } catch {
        if (!disposed) setUnavailable(true);
      } finally {
        if (!disposed) timer = setTimeout(refresh, 300);
      }
    }
    void refresh();
    return () => { disposed = true; clearTimeout(timer); };
  }, [native]);

  async function submit(id?: number) {
    setBusy(true);
    setError("");
    try {
      if (id === undefined) await invoke("enqueue_job");
      else await invoke("cancel_job", { id });
    } catch {
      setError(id === undefined
        ? "Quanta could not queue the job. Check Python and catalog status in Diagnostics, or wait for a slot."
        : "Quanta could not cancel the job. Check its current state and try again.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <Panel heading="Local jobs">
      {native && <Button busy={busy} disabled={unavailable} onClick={() => void submit()}>Run sample job</Button>}
      {!native && <p>Open the desktop application to run local jobs.</p>}
      {native && !jobs?.length && !unavailable && <p>{jobs ? "No recent jobs." : "Loading jobs…"}</p>}
      {unavailable && <StatusMessage tone="warning">Job history is unavailable. Check the local catalog in Diagnostics.</StatusMessage>}
      {error && <StatusMessage tone="warning" urgent>{error}</StatusMessage>}
      {jobs && jobs.length > 0 && (
        <ul className="diagnostic-events" aria-label="Recent jobs">
          {jobs.map((job) => (
            <li key={job.id}>
              <span>Sample job #{job.id}</span>
              <strong>{status[job.state]}</strong>
              {job.result !== null && <span>Sum of squares {job.result.toLocaleString()}</span>}
              {(job.state === "queued" || job.state === "running") && (
                <Button busy={busy} onClick={() => void submit(job.id)} aria-label={`Cancel job ${job.id}`}>Cancel</Button>
              )}
            </li>
          ))}
        </ul>
      )}
    </Panel>
  );
}
