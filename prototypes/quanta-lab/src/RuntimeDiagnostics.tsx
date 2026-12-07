import { invoke } from "@tauri-apps/api/core";
import { useEffect, useState } from "react";
import IpcDiagnostics from "./IpcDiagnostics";
import WorkerDiagnostics from "./WorkerDiagnostics";

const descriptions = {
  starting: "Starting Python…",
  ready: "Python ready",
  unconfigured: "Set QUANTA_LAB_PYTHON and relaunch Quanta Lab.",
  invalidPath: "QUANTA_LAB_PYTHON needs an absolute path.",
  missingRuntime: "Python executable or its loader is missing.",
  runtimeUnavailable: "Python could not be launched. Check the executable and its permissions.",
  missingDependency: "Python is missing packaging. Sync the locked runtime environment.",
  incompatibleRuntime: "Python runtime must be CPython 3.14.10.",
  incompatibleDependency: "Python requires packaging 25.0. Sync the locked runtime environment.",
  startupFailed: "Python exited or sent invalid output before it was ready.",
  startupTimedOut: "Python did not report readiness before the startup deadline.",
  crashed: "Python exited unexpectedly. Restart to recover.",
} as const;

interface Snapshot {
  generation: number;
  phase: keyof typeof descriptions;
  pid: number | null;
  startupMs: number | null;
  exitCode: number | null;
  signal: number | null;
}

export default function RuntimeDiagnostics() {
  const [snapshot, setSnapshot] = useState<Snapshot | null>(null);
  const [requested, setRequested] = useState<number | null>(null);
  const [readError, setReadError] = useState("");
  const [restartError, setRestartError] = useState("");

  useEffect(() => {
    let active = true;
    let timer: number;

    async function refresh() {
      try {
        const next = await invoke<Snapshot>("read_python_runtime");
        if (active) {
          setSnapshot(next);
          setRequested((current) => current !== null && next.generation > current ? null : current);
          setReadError("");
        }
      } catch (cause) {
        if (active) setReadError(String(cause));
      } finally {
        if (active) timer = window.setTimeout(() => void refresh(), 200);
      }
    }

    void refresh();
    return () => {
      active = false;
      window.clearTimeout(timer);
    };
  }, []);

  async function restart() {
    if (!snapshot) return;
    setRequested(snapshot.generation);
    setRestartError("");
    try {
      await invoke("restart_python_runtime");
    } catch (cause) {
      setRequested(null);
      setRestartError(String(cause));
    }
  }

  return (
    <>
      <section className="validation-section" aria-label="Python runtime lifecycle">
        <h3>Python runtime</h3>
        <p className="status-message" role="status">
          {requested !== null
            ? "Restart requested…"
            : snapshot ? descriptions[snapshot.phase] : "Reading runtime status…"}
        </p>
        {snapshot && (
          <p className="file-result">
            Attempt {snapshot.generation}
            {snapshot.pid !== null && ` · PID ${snapshot.pid}`}
            {snapshot.startupMs !== null && ` · Ready in ${snapshot.startupMs} ms`}
            {snapshot.exitCode !== null && ` · Exit ${snapshot.exitCode}`}
            {snapshot.signal !== null && ` · Signal ${snapshot.signal}`}
          </p>
        )}
        {(readError || restartError) && <p className="error" role="alert">{readError || restartError}</p>}
        <div className="button-row">
          <button
            className="control secondary"
            type="button"
            disabled={
              !snapshot || requested !== null || snapshot.phase === "starting" ||
              snapshot.phase === "unconfigured" || snapshot.phase === "invalidPath"
            }
            onClick={() => void restart()}
          >
            Restart Python
          </button>
        </div>
      </section>
      <WorkerDiagnostics ready={snapshot?.phase === "ready" && requested === null} />
      <IpcDiagnostics ready={snapshot?.phase === "ready" && requested === null} />
    </>
  );
}
