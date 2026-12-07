import { invoke, isTauri } from "@tauri-apps/api/core";
import { useEffect, useState } from "react";
import { Button, Panel, StatusMessage } from "@quanta/desktop/ui";

const messages = {
  starting: "Starting the local research runtime…",
  ready: "The local research runtime is ready. Local bridge v1 connected.",
  unconfigured: "Set QUANTA_PYTHON to the absolute path of the provisioned Python interpreter and relaunch Quanta.",
  unavailable: "Quanta could not open the configured interpreter. Check its location and executable permissions.",
  incompatible: "The configured interpreter must be CPython 3.14.10.",
  startupFailed: "The research runtime failed during startup. Check the pinned interpreter and try restarting.",
  timedOut: "The research runtime did not become ready in time. Restart it to try again.",
  protocolFailed: "The local bridge lost its session. Restart Python to reconnect.",
  crashed: "The research runtime stopped unexpectedly. Restart it to resume.",
} as const;

type Snapshot = { phase: keyof typeof messages; generation: number; pid: number | null };

export function PythonPanel() {
  const [status, setStatus] = useState<Snapshot>();
  const [unavailable, setUnavailable] = useState(false);
  const [restartFailed, setRestartFailed] = useState(false);
  const [restartingFrom, setRestartingFrom] = useState<number>();
  const native = isTauri();

  useEffect(() => {
    if (!native) return;
    let stopped = false;
    let timer: ReturnType<typeof setTimeout>;
    async function refresh() {
      try {
        const snapshot = await invoke<Snapshot>("python_status");
        if (!stopped) {
          setStatus(snapshot);
          setUnavailable(false);
          setRestartingFrom((from) => from === snapshot.generation ? from : undefined);
        }
      } catch {
        if (!stopped) setUnavailable(true);
      } finally {
        if (!stopped) timer = setTimeout(refresh, 400);
      }
    }
    void refresh();
    return () => { stopped = true; clearTimeout(timer); };
  }, [native]);

  async function restart() {
    setRestartFailed(false);
    setRestartingFrom(status?.generation);
    try {
      await invoke("python_restart");
    } catch {
      setRestartingFrom(undefined);
      setRestartFailed(true);
    }
  }

  const phase = status?.phase ?? "starting";
  const tone = phase === "ready" ? "success" : phase === "starting" ? "info" : "warning";
  const message = !native ? "Open the desktop application to use the Python runtime."
    : unavailable ? "The Python supervisor is unavailable. Relaunch Quanta to try again." : messages[phase];

  return (
    <Panel heading="Python runtime">
      <StatusMessage tone={unavailable ? "warning" : tone}>{message}</StatusMessage>
      <Button disabled={!native || unavailable || phase === "starting" || phase === "unconfigured"}
        busy={restartingFrom !== undefined} onClick={() => void restart()}>
        Restart Python
      </Button>
      {restartFailed && <StatusMessage tone="warning">The restart request failed. Try again or relaunch Quanta.</StatusMessage>}
    </Panel>
  );
}
