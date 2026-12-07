import { invoke } from "@tauri-apps/api/core";
import { Button } from "@quanta/desktop/ui";
import { useEffect, useState } from "react";
import "./decisionInspector.css";

export type AblationRequest = { node: string; forced: boolean };
type Ratio = [number, number] | null;
type Replay = { resultId: string; strategyRevision: string; netReturn: Ratio; maxDrawdown: Ratio; fills: number };
type Report = AblationRequest & {
  baseline: Replay; variant: Replay; deltaNetReturn: Ratio; deltaMaxDrawdown: Ratio;
};

const percentFormat = new Intl.NumberFormat(undefined, { style: "percent", maximumFractionDigits: 4 });
const decimalFormat = new Intl.NumberFormat(undefined, { maximumFractionDigits: 4, signDisplay: "exceptZero" });
const percent = (ratio: Ratio) => ratio ? percentFormat.format(ratio[0] / ratio[1]) : "Unavailable";
const points = (ratio: Ratio) => ratio ? `${decimalFormat.format(100 * ratio[0] / ratio[1])} pp` : "Unavailable";

export function AblationControls({ disabled, onRun }: { disabled: boolean; onRun: (request: AblationRequest) => void }) {
  const [node, setNode] = useState("");
  const [forced, setForced] = useState(false);
  const valid = /^[a-z][a-z0-9_-]{0,47}$/.test(node);
  return <details className="decision-inspector">
    <summary>Component ablation</summary>
    <form onSubmit={event => { event.preventDefault(); if (valid && !disabled) onRun({ node, forced }); }}>
      <label>Boolean component ID <input value={node} maxLength={48}
        onChange={event => setNode(event.currentTarget.value)} /></label>
      <label>Fixed output <select value={String(forced)} onChange={event => setForced(event.currentTarget.value === "true")}>
        <option value="false">False</option><option value="true">True</option>
      </select></label>
      <Button type="submit" disabled={disabled || !valid}>Queue ablation</Button>
    </form>
  </details>;
}

export function AblationReport({ id, onOpen }: { id: string; onOpen: (id: string) => void }) {
  const [report, setReport] = useState<Report>();
  const [error, setError] = useState("");
  useEffect(() => {
    let active = true;
    void invoke<Report>("component_ablation_result", { id }).then(
      value => { if (active) setReport(value); },
      reason => { if (active) setError(typeof reason === "string" ? reason : "Could not read the ablation result."); },
    );
    return () => { active = false; };
  }, [id]);
  return <section className="decision-inspector" aria-label="Component ablation result">
    <h4>Component ablation result</h4>
    {!report && <p role="status">{error || "Loading ablation result…"}</p>}
    {report && <>
      <p>{report.node} fixed to {String(report.forced)}</p>
      <code style={{ overflowWrap: "anywhere" }}>{id}</code>
      <div className="decision-inspector__table">
        <table aria-label="Paired ablation replays">
          <thead><tr><th scope="col">Replay</th><th scope="col">Net return</th>
            <th scope="col">Maximum drawdown</th><th scope="col">Fills</th><th scope="col">Result</th></tr></thead>
          <tbody>{([["Baseline", report.baseline], ["Ablated", report.variant]] as const).map(([label, replay]) =>
            <tr key={label}><th scope="row">{label}</th><td>{percent(replay.netReturn)}</td>
              <td>{percent(replay.maxDrawdown)}</td><td>{replay.fills}</td>
              <td><Button onClick={() => onOpen(replay.resultId)}>Open {label.toLowerCase()} result</Button></td></tr>,
          )}
          <tr><th scope="row">Change</th><td>{points(report.deltaNetReturn)}</td>
            <td>{points(report.deltaMaxDrawdown)}</td><td>{report.variant.fills - report.baseline.fills}</td><td /></tr></tbody>
        </table>
      </div>
    </>}
  </section>;
}
