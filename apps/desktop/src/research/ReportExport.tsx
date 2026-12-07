import { invoke } from "@tauri-apps/api/core";
import { Button } from "@quanta/desktop/ui";
import { useState } from "react";

type Report = { manifest: string; metrics: string };

export function ReportExport({ id }: { id: string }) {
  const [busy, setBusy] = useState(false);
  const [report, setReport] = useState<Report>();
  const [status, setStatus] = useState("");

  async function exportReport() {
    setBusy(true);
    setStatus("Verifying result and writing report…");
    try {
      setReport(await invoke<Report>("export_experiment_report", { id }));
      setStatus("Saved the report and metrics table.");
    } catch {
      setStatus("Could not export the verified result.");
    } finally {
      setBusy(false);
    }
  }

  return <details>
    <summary>Research report</summary>
    <Button busy={busy} onClick={() => void exportReport()}>Export report</Button>
    {status && <p role="status">{status}</p>}
    {report && <dl className="workspace-inspector">
      <dt>Report manifest</dt><dd><code style={{ overflowWrap: "anywhere" }}>{report.manifest}</code></dd>
      <dt>Metrics CSV</dt><dd><code style={{ overflowWrap: "anywhere" }}>{report.metrics}</code></dd>
    </dl>}
  </details>;
}
