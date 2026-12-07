import { invoke } from "@tauri-apps/api/core";
import { Button } from "@quanta/desktop/ui";
import { useState } from "react";
import { OptimizationHeatmap, OutcomePlot, formatPlotPercent } from "./OptimizationPlots";
import type { Observation } from "./optimizationPlots";
import type { ExperimentJob } from "./ExperimentQueueDetails";
import "./decisionInspector.css";

type Effect = {
  parameter: string;
  from: number;
  to: number;
  minimum: string;
  median: string;
  maximum: string;
  pairs: { controls: Record<string, number>; fromResult: string; toResult: string; delta: string }[];
};

type Report = {
  id: string; batchId: number; trialCount: number; comparedTrials: number;
  observations: Observation[]; effects: Effect[];
};

const number = new Intl.NumberFormat(undefined, { maximumFractionDigits: 4, signDisplay: "exceptZero" });
const points = (value: string) => `${number.format(Number(value) * 100)} pp`;
const name = (parameter: string) => parameter.replace(/_/g, " ");

export function ParameterSensitivityDetails({ jobs, onOpen }: { jobs: ExperimentJob[]; onOpen: (id: string) => void }) {
  const recent = [...new Set(jobs.flatMap(job =>
    job.batchId !== null && job.batchKind !== "dataset" ? [job.batchId] : [],
  ))];
  const [selected, setSelected] = useState<string>();
  const [report, setReport] = useState<Report>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const value = selected ?? recent[0] ?? "";
  const batchId = Number(value);
  const valid = Number.isInteger(batchId) && batchId > 0 && batchId <= 4294967295;

  async function analyze() {
    setSelected(String(batchId));
    setBusy(true);
    setError("");
    setReport(undefined);
    try {
      setReport(await invoke<Report>("parameter_sensitivity", { batchId }));
    } catch (reason) {
      setError(typeof reason === "string" ? reason : "Could not analyze the parameter search.");
    } finally {
      setBusy(false);
    }
  }

  return <details className="decision-inspector">
    <summary>Parameter sensitivity</summary>
    <form onSubmit={event => { event.preventDefault(); if (valid && !busy) void analyze(); }}>
      <label>Parameter search ID <input type="number" min={1} max={4294967295} list="sensitivity-recent-studies"
        disabled={busy} value={value}
        onChange={event => { setSelected(event.currentTarget.value); setReport(undefined); setError(""); }} /></label>
      <datalist id="sensitivity-recent-studies">{recent.map(id => <option key={id} value={id} />)}</datalist>
      <Button type="submit" disabled={!valid} busy={busy}>Analyze sensitivity</Button>
    </form>
    {error && <p role="status">{error}</p>}
    {report && <>
      <p role="status">Search {report.batchId} · {report.comparedTrials} of {report.trialCount} original trials have comparable returns</p>
      <OutcomePlot title="Trial return history" xLabel="Original trial order" yLabel="Net return"
        points={report.observations.map(point => ({
          x: point.trial, y: Number(point.netReturn), resultId: point.resultId,
          label: `Trial ${point.trial} · ${formatPlotPercent(Number(point.netReturn))} net return`,
        }))}
        xBounds={[1, Math.max(2, report.trialCount)]} xFormat={String} onOpen={onOpen} />
      <OptimizationHeatmap key={report.id} points={report.observations} onOpen={onOpen} />
      {report.effects.length === 0 ? <p>No saved pairs differ in just one parameter.</p> : <>
        <p>Net-return change between neighboring observed values with all other parameters held fixed.</p>
        <div className="decision-inspector__table">
          <table aria-label="Parameter sensitivity results">
            <thead><tr><th scope="col">Parameter change</th><th scope="col">Median return change</th>
              <th scope="col">Range</th><th scope="col">Matched pairs</th></tr></thead>
            <tbody>{report.effects.map(effect => <tr key={`${effect.parameter}:${effect.from}:${effect.to}`}>
              <th scope="row">{name(effect.parameter)} {effect.from} → {effect.to}</th>
              <td>{points(effect.median)}</td>
              <td>{points(effect.minimum)} to {points(effect.maximum)}</td>
              <td><details><summary>{effect.pairs.length}</summary>
                <ul>{effect.pairs.map(pair => <li key={pair.fromResult}>
                  {Object.entries(pair.controls).map(([key, fixed]) => `${name(key)} ${fixed}`).join(" · ")}
                  <div>{points(pair.delta)} <Button onClick={() => onOpen(pair.fromResult)}>Open lower value</Button>
                    <Button onClick={() => onOpen(pair.toResult)}>Open higher value</Button></div>
                </li>)}</ul>
              </details></td>
            </tr>)}</tbody>
          </table>
        </div>
      </>}
      <code style={{ overflowWrap: "anywhere" }}>{report.id}</code>
    </>}
  </details>;
}
