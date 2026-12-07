import { Button } from "@quanta/desktop/ui";
import { invoke } from "@tauri-apps/api/core";
import { useState } from "react";
import { OutcomePlot, formatPlotPercent, type PlotPoint } from "./OptimizationPlots";
import type { ExperimentJob } from "./ExperimentQueueDetails";
import "./decisionInspector.css";

type ParetoStudy = {
  id: number;
  trialBudget: number;
  trials: {
    id: number;
    state: ExperimentJob["state"];
    parameters: Record<string, number> | null;
    resultId: string | null;
    netReturn: number | null;
    maxDrawdown: number | null;
    onFrontier: boolean | null;
  }[];
};

const percentFormat = new Intl.NumberFormat(undefined, { style: "percent", maximumFractionDigits: 4 });
const percent = (value: number | null) => value === null ? "—" : percentFormat.format(value);
const trialStates: Record<ExperimentJob["state"], string> = {
  queued: "Queued", running: "Running", cancelling: "Cancelling", complete: "Objective unavailable",
  failed: "Failed", cancelled: "Cancelled", interrupted: "Interrupted",
};

export function ParetoStudyDetails({ jobs, onOpen }: { jobs: ExperimentJob[]; onOpen: (id: string) => void }) {
  const recent = [...new Set(jobs.flatMap(job => job.searchMode === "return_drawdown" && job.batchId !== null
    ? [job.batchId] : []))];
  const [input, setInput] = useState<string>();
  const [analysis, setAnalysis] = useState<ParetoStudy>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const batchId = Number(input ?? recent[0]);
  const valid = Number.isInteger(batchId) && batchId > 0 && batchId <= 4294967295;
  const study = analysis?.id === batchId ? analysis : undefined;

  const points = study?.trials.flatMap((trial): PlotPoint[] =>
    trial.onFrontier === null || trial.resultId === null || trial.maxDrawdown === null || trial.netReturn === null ? [] : [{
      x: trial.maxDrawdown, y: trial.netReturn, resultId: trial.resultId, frontier: trial.onFrontier,
      label: `Trial ${trial.id} · return ${percent(trial.netReturn)} · drawdown ${percent(trial.maxDrawdown)} · ${trial.onFrontier ? "on frontier" : "dominated"}`,
    }],
  ) ?? [];

  async function analyze() {
    setInput(String(batchId));
    setBusy(true);
    setError("");
    try {
      setAnalysis(await invoke<ParetoStudy>("experiment_pareto", { batchId }));
    } catch (reason) {
      setAnalysis(undefined);
      setError(typeof reason === "string" ? reason : "Could not load the study.");
    } finally {
      setBusy(false);
    }
  }

  return <details className="decision-inspector">
    <summary>Pareto frontier</summary>
    <form onSubmit={event => { event.preventDefault(); if (valid && !busy) void analyze(); }}>
      <label>Optuna study ID <input type="number" min={1} max={4294967295} list="pareto-recent-studies"
        value={input ?? recent[0] ?? ""} disabled={busy}
        onChange={event => { setInput(event.currentTarget.value); setError(""); }} /></label>
      <datalist id="pareto-recent-studies">{recent.map(id => <option key={id} value={id} />)}</datalist>
      <Button type="submit" disabled={!valid} busy={busy}>{study ? "Refresh frontier" : "Analyze study"}</Button>
    </form>
    {error && <p role="status">{error}</p>}
    {study && <>
      <p role="status">Study {study.id} · {study.trials.filter(trial => trial.onFrontier === true).length} on frontier
        {" · "}{study.trials.filter(trial => trial.onFrontier !== null).length} comparable of {study.trialBudget} trials</p>
      <OutcomePlot title="Return and drawdown frontier" xLabel="Maximum drawdown" yLabel="Net return"
        points={points} xFormat={formatPlotPercent} xFloor={0} onOpen={onOpen} />
      <div className="decision-inspector__table">
        <table aria-label="Pareto analysis trials">
          <thead><tr>
            <th scope="col">Trial</th><th scope="col">Parameters</th><th scope="col">Net return ↑</th>
            <th scope="col">Max drawdown ↓</th><th scope="col">Status</th><th scope="col">Result</th>
          </tr></thead>
          <tbody>{study.trials.map(trial => <tr key={trial.id}>
            <th scope="row">{trial.id}</th>
            <td>{trial.parameters ? Object.entries(trial.parameters)
              .map(([key, value]) => `${key.replace(/_/g, " ")} ${value}`).join(" · ") : "—"}</td>
            <td>{percent(trial.netReturn)}</td>
            <td>{percent(trial.maxDrawdown)}</td>
            <td>{trial.onFrontier === null ? trialStates[trial.state] : trial.onFrontier ? "On frontier" : "Dominated"}</td>
            <td>{trial.resultId && <Button aria-label={`Open result for trial ${trial.id}`}
              onClick={() => trial.resultId && onOpen(trial.resultId)}>Open result</Button>}</td>
          </tr>)}</tbody>
        </table>
      </div>
    </>}
  </details>;
}
