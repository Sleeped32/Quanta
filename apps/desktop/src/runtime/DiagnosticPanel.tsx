import { invoke, isTauri } from "@tauri-apps/api/core";
import { useEffect, useState } from "react";
import { Panel, StatusMessage } from "@quanta/desktop/ui";

const messages = {
  uiRenderFailed: "The workspace view failed. Restore the workspace from its saved state.",
  uiOperationFailed: "A desktop operation failed. Retry the action.",
  desktopOpened: "Quanta opened.",
  catalogReady: "The local catalog opened.",
  catalogUnavailable: "The local catalog could not open. Check app data permissions.",
  pythonReady: "The Python bridge connected.",
  pythonUnconfigured: "Set QUANTA_PYTHON and relaunch to use the research runtime.",
  pythonUnavailable: "Check the configured interpreter path and executable permissions.",
  pythonIncompatible: "Provision CPython 3.14.10 and relaunch Quanta.",
  pythonStartupFailed: "Python failed during startup. Check the configured interpreter and retry.",
  pythonTimedOut: "The Python bridge timed out. Restart Python to reconnect.",
  pythonProtocolFailed: "The Python bridge session ended. Restart Python to reconnect.",
  pythonCrashed: "The Python process stopped. Restart Python to resume.",
} as const;

type Entry = { id: number; at: number; code: keyof typeof messages };

export function DiagnosticPanel() {
  const [entries, setEntries] = useState<Entry[]>();
  const [unavailable, setUnavailable] = useState(false);

  useEffect(() => {
    if (!isTauri()) return;
    let stopped = false;
    let timer: ReturnType<typeof setTimeout>;
    async function refresh() {
      try {
        const events = await invoke<Entry[]>("diagnostic_entries");
        if (!stopped) {
          setEntries(events);
          setUnavailable(false);
        }
      } catch {
        if (!stopped) setUnavailable(true);
      } finally {
        if (!stopped) timer = setTimeout(refresh, 1500);
      }
    }
    void refresh();
    return () => { stopped = true; clearTimeout(timer); };
  }, []);

  return (
    <Panel heading="Recent diagnostics">
      {!isTauri() && <p>Open the desktop application to view its local diagnostics.</p>}
      {unavailable && <StatusMessage tone="warning">Recent diagnostics are unavailable. Check app data permissions.</StatusMessage>}
      {isTauri() && !unavailable && !entries?.length && <p>{entries ? "No events recorded." : "Loading events…"}</p>}
      {entries && entries.length > 0 && (
        <ul className="diagnostic-events">
          {entries.slice(0, 12).map(({ id, at, code }) => (
            <li key={id}>
              <time dateTime={new Date(at * 1000).toISOString()}>{new Date(at * 1000).toLocaleString()}</time>
              <span>{messages[code]}</span>
              <code>#{id}</code>
            </li>
          ))}
        </ul>
      )}
    </Panel>
  );
}
