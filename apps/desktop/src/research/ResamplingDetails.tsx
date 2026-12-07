import { invoke } from "@tauri-apps/api/core";
import { Button } from "@quanta/desktop/ui";
import { useState } from "react";
import { UncertaintyDetails } from "./UncertaintyDetails";
import "./decisionInspector.css";

type ResamplingReport = {
  id: string;
  paths: number;
  steps: number;
  block: number;
  seed: number;
  availableReturns: number;
  eligibleBlocks: number;
  outcomes: { netReturn: string; maxDrawdown: string }[];
};

const PAGE_SIZE = 20;
const percentages = new Intl.NumberFormat(undefined, { style: "percent", maximumFractionDigits: 4 });
const percent = (value: string) => Number.isFinite(Number(value)) ? percentages.format(Number(value)) : `${value} × 100%`;

export function ResamplingDetails({ id, markCount }: { id: string; markCount: number }) {
  const initialSteps = Math.max(2, Math.min(markCount - 1, 120));
  const [paths, setPaths] = useState(128);
  const [steps, setSteps] = useState(initialSteps);
  const [block, setBlock] = useState(Math.min(8, initialSteps));
  const [seed, setSeed] = useState(42);
  const [page, setPage] = useState(0);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [report, setReport] = useState<ResamplingReport>();
  const valid = [paths, steps, block, seed].every(Number.isInteger) && paths >= 1 && paths <= 512
    && steps >= 2 && steps <= 100000 && paths * steps <= 2000000
    && block >= 2 && block <= Math.min(256, steps) && seed >= 0 && seed <= 4294967295;
  const fields = [
    { label: "Paths", value: paths, update: setPaths, min: 1, max: 512 },
    { label: "Steps per path", value: steps, update: setSteps, min: 2, max: 100000 },
    { label: "Returns per block", value: block, update: setBlock, min: 2, max: 256 },
    { label: "Seed", value: seed, update: setSeed, min: 0, max: 4294967295 },
  ];

  async function simulate() {
    setBusy(true);
    setError("");
    setReport(undefined);
    try {
      setReport(await invoke<ResamplingReport>("resample_experiment", { id, settings: { paths, steps, block, seed } }));
      setPage(0);
    } catch (reason) {
      setError(typeof reason === "string" ? reason : "Could not resample the saved result.");
    } finally {
      setBusy(false);
    }
  }

  return <details className="decision-inspector">
    <summary>Monte Carlo resampling</summary>
    <p>Sample contiguous blocks of historical equity returns. Simulated paths use up to two million steps in total.</p>
    <form onSubmit={event => { event.preventDefault(); if (valid && !busy) void simulate(); }}>
      {fields.map(field => <label key={field.label}>{field.label} <input type="number"
        min={field.min} max={field.max} value={Number.isNaN(field.value) ? "" : field.value} disabled={busy}
        onChange={event => field.update(event.currentTarget.valueAsNumber)} /></label>)}
      <Button type="submit" disabled={!valid} busy={busy}>Run resampling</Button>
    </form>
    {error && <p role="status">{error}</p>}
    {report && <>
      <p role="status">{report.paths} paths · {report.steps} steps · Block {report.block} · Seed {report.seed}</p>
      <p>{report.availableReturns} usable returns · {report.eligibleBlocks} eligible blocks</p>
      <code style={{ overflowWrap: "anywhere" }}>{report.id}</code>
      <div className="decision-inspector__table">
        <table aria-label="Simulated path outcomes">
          <thead><tr><th scope="col">Path</th><th scope="col">Net return</th><th scope="col">Maximum drawdown</th></tr></thead>
          <tbody>{report.outcomes.slice(page, page + PAGE_SIZE).map((outcome, index) =>
            <tr key={page + index}><th scope="row">{page + index + 1}</th>
              <td>{percent(outcome.netReturn)}</td><td>{percent(outcome.maxDrawdown)}</td></tr>)}</tbody>
        </table>
      </div>
      {report.paths > PAGE_SIZE && <>
        <Button disabled={page === 0} onClick={() => setPage(page - PAGE_SIZE)}>Previous paths</Button>
        <Button disabled={page + PAGE_SIZE >= report.paths} onClick={() => setPage(page + PAGE_SIZE)}>Next paths</Button>
      </>}
    </>}
    <UncertaintyDetails key={report?.id ?? id} suggestedId={report?.id} />
  </details>;
}
