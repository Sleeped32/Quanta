import { invoke } from "@tauri-apps/api/core";
import { Button } from "@quanta/desktop/ui";
import { useState, type FormEvent } from "react";
import { comparisonDifferences, normaliseResultId, type SavedComparisonResult } from "./experimentComparison";

const maxRuns = 4;
const unavailable = "Unavailable";

function amount(value: string | null | undefined, asset?: string | null): string {
  if (value == null) return unavailable;
  return asset ? `${value} ${asset}` : value;
}

function relative(value: [number, number] | null | undefined): string {
  return value ? (100 * value[0] / value[1]).toFixed(2) + "%" : unavailable;
}

const rows: [string, (run: SavedComparisonResult) => string][] = [
  ["Strategy", run => run.config.strategy ?? unavailable],
  ["Strategy revision", run => run.config.strategy_revision_id?.slice(0, 12) ?? unavailable],
  ["Dataset", run => run.config.dataset_id.slice(0, 12)],
  ["Starting cash", run => amount(run.config.initial_cash, run.quoteAsset)],
  ["Fee policy", run => run.config.fee_bps === undefined ? unavailable : `${run.config.fee_bps} bp`],
  ["Slippage policy", run => run.config.slippage_bps === undefined ? unavailable : `${run.config.slippage_bps} bp`],
  ["Engine", run => run.engine ?? unavailable],
  ["Metric registry", run => run.metricRegistryVersion?.toString() ?? unavailable],
  ["Net return", run => relative(run.metrics.net_return)],
  ["Maximum drawdown", run => relative(run.metrics.max_drawdown)],
  ["Final equity", run => amount(run.metrics.final_equity, run.quoteAsset)],
  ["Net P&L", run => amount(run.metrics.net_pnl, run.quoteAsset)],
  ["Execution fees", run => amount(run.metrics.fees, run.quoteAsset)],
  ["Fills", run => run.fillCount.toLocaleString()],
  ["Closed trades", run => run.metrics.closed_trade_count?.toLocaleString() ?? unavailable],
];

export function CompareExperiments({ current, onOpen }: {
  current?: SavedComparisonResult; onOpen: (id: string) => void;
}) {
  const [runs, setRuns] = useState<SavedComparisonResult[]>([]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [status, setStatus] = useState("");
  const differences = comparisonDifferences(runs);

  function add(result: SavedComparisonResult) {
    setRuns(previous => previous.length < maxRuns && !previous.some(run => run.id === result.id)
      ? [...previous, result] : previous);
    setStatus("");
  }

  async function addById(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy || runs.length >= maxRuns) return;
    const id = normaliseResultId(input);
    if (!id) { setStatus("Enter a valid saved result ID."); return; }
    if (runs.some(run => run.id === id)) { setStatus("That result is already in the comparison."); return; }
    setBusy(true);
    setStatus("Verifying the saved result…");
    try {
      const result = await invoke<SavedComparisonResult>("experiment_result", { id });
      add(result);
      setInput("");
    } catch {
      setStatus("Could not verify that saved result.");
    } finally {
      setBusy(false);
    }
  }

  return <details className="decision-inspector">
    <summary>Compare saved experiments</summary>
    <form onSubmit={event => void addById(event)}>
      <label>Result ID <input value={input} onChange={event => setInput(event.currentTarget.value)} /></label>
      <Button type="submit" disabled={busy || !input.trim() || runs.length >= maxRuns}>Add result</Button>
      <Button disabled={busy || !current || runs.length >= maxRuns || runs.some(run => run.id === current.id)}
        onClick={() => current && add(current)}>Add open result</Button>
    </form>
    {status && <p role="status">{status}</p>}
    {runs.length < 2 ? <p>Add two to four saved results to compare.</p> : differences.length > 0
      && <p>Conditions differ · {differences.join(" · ")}</p>}
    {runs.length > 0 && <div className="decision-inspector__table">
      <table aria-label="Saved experiment comparison">
        <thead><tr><th scope="col">Metric or input</th>{runs.map(run => <th scope="col" key={run.id}>
          <Button title={run.id} onClick={() => onOpen(run.id)}>{run.id.slice(0, 12)}</Button>
          <Button aria-label={`Remove result ${run.id.slice(0, 12)}`} onClick={() =>
            setRuns(previous => previous.filter(item => item.id !== run.id))}>Remove</Button>
        </th>)}</tr></thead>
        <tbody>{rows.map(([label, read]) => <tr key={label}>
          <th scope="row">{label}</th>{runs.map(run => <td key={run.id}>{read(run)}</td>)}
        </tr>)}</tbody>
      </table>
    </div>}
  </details>;
}
