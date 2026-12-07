import { invoke } from "@tauri-apps/api/core";
import { useEffect, useRef, useState } from "react";

const scenarios = {
  normal: "Complete normally",
  crash: "Crash worker",
  memory_limit: "Exceed memory limit",
  timeout: "Exceed time limit",
} as const;

type Scenario = keyof typeof scenarios;
type Command =
  | { op: "list" }
  | { op: "submit"; scenario: Scenario }
  | { op: "cancel" | "resume"; job: number };

interface Job {
  id: number;
  scenario: Scenario;
  state: "queued" | "running" | "succeeded" | "failed" | "cancelled" | "interrupted";
  completed: number;
  total: number;
  resumedFrom: number | null;
  workerPid: number | null;
  artifact: { size: number; sha256: string } | null;
  reason: string | null;
}

interface Snapshot {
  slots: number;
  jobs: Job[];
}

const reasons: Record<string, string> = {
  user_cancelled: "Cancelled by request",
  coordinator_interrupted: "Coordinator interrupted",
  worker_crashed: "Worker crashed",
  memory_limit: "Memory limit reached",
  wall_limit: "Time limit reached",
  worker_start: "Worker could not start",
  artifact_invalid: "Artifact verification failed",
};

export default function WorkerDiagnostics({ ready }: { ready: boolean }) {
  const [snapshot, setSnapshot] = useState<Snapshot | null>(null);
  const [scenario, setScenario] = useState<Scenario>("normal");
  const [pending, setPending] = useState(false);
  const [readError, setReadError] = useState("");
  const [actionError, setActionError] = useState("");
  const action = useRef(0);
  const busy = useRef(false);

  useEffect(() => {
    if (!ready) return;
    let active = true;
    let timer: number;
    async function refresh() {
      const revision = action.current;
      try {
        if (!busy.current) {
          const next = await invoke<Snapshot>("worker_queue", { command: { op: "list" } });
          if (active && revision === action.current) {
            setSnapshot(next);
            setReadError("");
          }
        }
      } catch (cause) {
        if (active && revision === action.current) setReadError(String(cause));
      } finally {
        if (active) timer = window.setTimeout(() => void refresh(), 150);
      }
    }
    void refresh();
    return () => {
      active = false;
      clearTimeout(timer);
    };
  }, [ready]);

  async function send(command: Command) {
    if (busy.current) return;
    busy.current = true;
    action.current++;
    setPending(true);
    setActionError("");
    try {
      setSnapshot(await invoke<Snapshot>("worker_queue", { command }));
      setReadError("");
    } catch (cause) {
      setActionError(String(cause));
    } finally {
      busy.current = false;
      setPending(false);
    }
  }

  const available = ready && snapshot !== null && !readError && !pending;
  const running = snapshot?.jobs.filter((job) => job.state === "running").length ?? 0;
  return (
    <section className="validation-section" aria-label="Worker queue">
      <h3>Worker queue</h3>
      <div className="button-row">
        <select aria-label="Worker scenario" value={scenario} onChange={(event) => setScenario(event.target.value as Scenario)}>
          {Object.entries(scenarios).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
        </select>
        <button type="button" className="control" disabled={!available} onClick={() => void send({ op: "submit", scenario })}>
          Queue job
        </button>
      </div>
      <p className="file-result" role="status">
        {snapshot ? `${running} of ${snapshot.slots} slots active` : ready ? "Reading queue…" : "Waiting for Python"}
      </p>
      {(readError || actionError) && <p className="error" role="alert">{readError || actionError}</p>}
      {snapshot && snapshot.jobs.length > 0 && (
        <ul className="worker-jobs">
          {[...snapshot.jobs].reverse().map((job) => (
            <li key={job.id}>
              <div>
                <strong>#{job.id} · {job.state}</strong>
                <span> · {job.completed}/{job.total}</span>
              </div>
              <small>
                {job.reason ? reasons[job.reason] ?? job.reason : scenarios[job.scenario]}
                {job.resumedFrom !== null && ` · From #${job.resumedFrom}`}
                {job.workerPid !== null && ` · PID ${job.workerPid}`}
                {job.artifact && ` · SHA-256 ${job.artifact.sha256.slice(0, 8)}`}
              </small>
              {(job.state === "running" || job.state === "queued") && (
                <button className="control secondary" type="button" aria-label={`Cancel job ${job.id}`}
                  disabled={!available} onClick={() => void send({ op: "cancel", job: job.id })}>Cancel</button>
              )}
              {job.state === "interrupted" && job.scenario === "normal" && job.completed > 0 && (
                <button className="control secondary" type="button" aria-label={`Resume job ${job.id}`}
                  disabled={!available} onClick={() => void send({ op: "resume", job: job.id })}>Resume</button>
              )}
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
