import { invoke } from "@tauri-apps/api/core";
import { useState } from "react";

interface Measurements {
  handshakeMs: number;
  echoP50Us: number;
  echoP95Us: number;
  artifactMs: number;
}

interface Report {
  streams: Measurements;
  socket: Measurements;
  artifactBytes: number;
  echoSamples: number;
  artifactSha256: string;
}

export default function IpcDiagnostics({ ready }: { ready: boolean }) {
  const [pending, setPending] = useState(false);
  const [report, setReport] = useState<Report | null>(null);
  const [error, setError] = useState("");

  async function compare() {
    setPending(true);
    setReport(null);
    setError("");
    try {
      setReport(await invoke<Report>("compare_python_ipc"));
    } catch (cause) {
      setError(String(cause));
    } finally {
      setPending(false);
    }
  }

  return (
    <section className="validation-section" aria-label="Local Python IPC">
      <h3>Local Python IPC</h3>
      <div className="button-row">
        <button
          className="control secondary"
          type="button"
          disabled={!ready || pending}
          onClick={() => void compare()}
        >
          Compare transports
        </button>
      </div>
      {pending && <p className="file-result" role="status">Checking both transports…</p>}
      {error && <p className="error" role="alert">{error}</p>}
      {report && (
        <>
          <p className="file-result" role="status">
            Both passed · {report.echoSamples.toLocaleString()} echoes each ·{" "}
            {(report.artifactBytes / 1_048_576).toFixed(0)} MiB artifact verified
          </p>
          <table aria-label="IPC timings">
            <thead>
              <tr><th scope="col">Metric</th><th scope="col">Pipes</th><th scope="col">Socket</th></tr>
            </thead>
            <tbody>
              {([
                ["Spawn + handshake", "handshakeMs", "ms"],
                ["Echo median", "echoP50Us", "µs"],
                ["Echo p95", "echoP95Us", "µs"],
                ["Publish + verify", "artifactMs", "ms"],
              ] as const).map(([label, name, unit]) => (
                <tr key={name}>
                  <th scope="row">{label} ({unit})</th>
                  <td>{report.streams[name].toFixed(1)}</td>
                  <td>{report.socket[name].toFixed(1)}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <p className="file-result" title={report.artifactSha256}>
            SHA-256 {report.artifactSha256.slice(0, 12)}…
          </p>
        </>
      )}
    </section>
  );
}
