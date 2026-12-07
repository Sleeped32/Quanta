import { invoke } from "@tauri-apps/api/core";
import { Button } from "@quanta/desktop/ui";
import { useState } from "react";

type Percentiles = { p05: string; median: string; p95: string };
type UncertaintyReport = {
  id: string;
  paths: number;
  netReturn: Percentiles;
  maxDrawdown: Percentiles;
  lossRate: { count: number; estimate: string; lower95: string; upper95: string };
};

const format = new Intl.NumberFormat(undefined, { style: "percent", maximumFractionDigits: 4 });
const percent = (value: string) => Number.isFinite(Number(value)) ? format.format(Number(value)) : `${value} × 100%`;

export function UncertaintyDetails({ suggestedId }: { suggestedId?: string }) {
  const [input, setInput] = useState(suggestedId ?? "");
  const [report, setReport] = useState<UncertaintyReport>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const id = input.trim();
  const valid = /^[0-9a-f]{64}$/.test(id);

  async function analyze() {
    setBusy(true);
    setReport(undefined);
    setError("");
    try {
      setReport(await invoke<UncertaintyReport>("analyze_resampling", { id }));
    } catch (reason) {
      setError(typeof reason === "string" ? reason : "Could not analyze the simulated paths.");
    } finally {
      setBusy(false);
    }
  }

  return <details>
    <summary>Statistical uncertainty</summary>
    <form onSubmit={event => { event.preventDefault(); if (valid && !busy) void analyze(); }}>
      <label>Resampling report ID <input value={input} disabled={busy}
        onChange={event => { setInput(event.currentTarget.value); setReport(undefined); setError(""); }} /></label>
      <Button type="submit" disabled={!valid} busy={busy}>Analyze uncertainty</Button>
    </form>
    {error && <p role="status">{error}</p>}
    {report && <>
      <p role="status">Empirical percentiles across {report.paths} simulated paths</p>
      <div className="decision-inspector__table">
        <table aria-label="Central 90 percent of simulated paths">
          <thead><tr><th scope="col">Outcome</th><th scope="col">5th percentile</th>
            <th scope="col">Median</th><th scope="col">95th percentile</th></tr></thead>
          <tbody>{([
            ["Net return", report.netReturn],
            ["Maximum drawdown", report.maxDrawdown],
          ] as const).map(([label, row]) => <tr key={label}>
            <th scope="row">{label}</th><td>{percent(row.p05)}</td><td>{percent(row.median)}</td><td>{percent(row.p95)}</td>
          </tr>)}</tbody>
        </table>
      </div>
      <p>Losses in {report.lossRate.count} of {report.paths} paths · {percent(report.lossRate.estimate)}</p>
      <p>95% Wilson interval for Monte Carlo error in the simulated loss rate · {percent(report.lossRate.lower95)} to {percent(report.lossRate.upper95)}</p>
      <code style={{ overflowWrap: "anywhere" }}>{report.id}</code>
    </>}
  </details>;
}
