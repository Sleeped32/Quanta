import { invoke } from "@tauri-apps/api/core";
import { Button } from "@quanta/desktop/ui";
import { useEffect, useState } from "react";
import "./decisionInspector.css";

export type CostSensitivityRequest = { fee_increase: number; slippage_increase: number };
type Ratio = [number, number] | null;
type Scenario = {
  name: "baseline" | "fee" | "slippage" | "combined";
  resultId: string; feeBps: number; slippageBps: number;
  netReturn: Ratio; deltaNetReturn: Ratio; maxDrawdown: Ratio;
  fees: string; slippageCost: string; totalCost: string; fills: number;
};
type Report = { quoteAsset: string; scenarios: Scenario[] };

const labels: Record<Scenario["name"], string> = {
  baseline: "Baseline", fee: "Higher fee", slippage: "Higher slippage", combined: "Combined",
};
const percentFormat = new Intl.NumberFormat(undefined, { style: "percent", maximumFractionDigits: 4 });
const signed = new Intl.NumberFormat(undefined, { maximumFractionDigits: 4, signDisplay: "exceptZero" });
const percent = (ratio: Ratio) => ratio ? percentFormat.format(ratio[0] / ratio[1]) : "Unavailable";
const points = (ratio: Ratio) => ratio ? `${signed.format(100 * ratio[0] / ratio[1])} pp` : "Unavailable";

export function CostSensitivityControls({ disabled, baseFee, baseSlippage, onRun }: {
  disabled: boolean; baseFee: number; baseSlippage: number; onRun: (request: CostSensitivityRequest) => void;
}) {
  const [fee, setFee] = useState(10);
  const [slippage, setSlippage] = useState(10);
  const valid = Number.isInteger(fee) && Number.isInteger(slippage) && fee >= 0 && slippage >= 0
    && fee + slippage > 0 && baseFee + fee <= 9999 && baseSlippage + slippage <= 9999;
  return <details className="decision-inspector">
    <summary>Execution-cost sensitivity</summary>
    <form onSubmit={event => {
      event.preventDefault();
      if (valid && !disabled) onRun({ fee_increase: fee, slippage_increase: slippage });
    }}>
      <label>Fee increase (bps) <input type="number" min={0} max={9999 - baseFee}
        value={Number.isNaN(fee) ? "" : fee} onChange={event => setFee(event.currentTarget.valueAsNumber)} /></label>
      <label>Slippage increase (bps) <input type="number" min={0} max={9999 - baseSlippage}
        value={Number.isNaN(slippage) ? "" : slippage} onChange={event => setSlippage(event.currentTarget.valueAsNumber)} /></label>
      <Button type="submit" disabled={disabled || !valid}>Queue cost study</Button>
    </form>
  </details>;
}

export function CostSensitivityReport({ id, onOpen }: { id: string; onOpen: (id: string) => void }) {
  const [report, setReport] = useState<Report>();
  const [error, setError] = useState("");
  useEffect(() => {
    let active = true;
    void invoke<Report>("execution_cost_result", { id }).then(
      value => { if (active) setReport(value); },
      reason => { if (active) setError(typeof reason === "string" ? reason : "Could not read the execution-cost study."); },
    );
    return () => { active = false; };
  }, [id]);
  return <section className="decision-inspector" aria-label="Execution-cost study result">
    <h4>Execution-cost study result</h4>
    {!report && <p role="status">{error || "Loading execution-cost study…"}</p>}
    {report && <>
      <code style={{ overflowWrap: "anywhere" }}>{id}</code>
      <div className="decision-inspector__table">
        <table aria-label="Execution-cost scenario results">
          <thead><tr><th scope="col">Scenario</th><th scope="col">Fee / slippage (bps)</th>
            <th scope="col">Net return</th><th scope="col">Change from baseline</th><th scope="col">Maximum drawdown</th>
            <th scope="col">Execution costs ({report.quoteAsset})</th><th scope="col">Result</th></tr></thead>
          <tbody>{report.scenarios.map(scenario => <tr key={scenario.name}>
            <th scope="row">{labels[scenario.name]}</th><td>{scenario.feeBps} / {scenario.slippageBps}</td>
            <td>{percent(scenario.netReturn)}</td><td>{points(scenario.deltaNetReturn)}</td><td>{percent(scenario.maxDrawdown)}</td>
            <td>{scenario.totalCost}<div>Fees {scenario.fees} · Slippage {scenario.slippageCost}</div><div>{scenario.fills} fills</div></td>
            <td><Button aria-label={`Open ${labels[scenario.name]} result`} onClick={() => onOpen(scenario.resultId)}>Open result</Button></td>
          </tr>)}</tbody>
        </table>
      </div>
    </>}
  </section>;
}
