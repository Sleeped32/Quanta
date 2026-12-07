import { invoke } from "@tauri-apps/api/core";
import { Button } from "@quanta/desktop/ui";
import { useEffect, useState } from "react";
import "./decisionInspector.css";

type Ratio = [number, number] | null;
type Trial = { parameters: Record<string, number>; netReturn: Ratio; result: string };
type Fold = {
  fold: number;
  startMs: number;
  cutoffMs: number;
  endMs: number;
  trainBars: number;
  testBars: number;
  trainExcluded: number;
  testExcluded: number;
  trainGaps: number;
  testGaps: number;
  selectedParameters: Record<string, number>;
  trainingTrials: Trial[];
  testNetReturn: Ratio;
  testResult: string;
};
type Report = { config: { train_bars: number; test_bars: number }; folds: Fold[] };

const percentFormat = new Intl.NumberFormat(undefined, { style: "percent", maximumFractionDigits: 4 });
const utc = new Intl.DateTimeFormat(undefined, { dateStyle: "short", timeStyle: "short", timeZone: "UTC" });
const percent = (ratio: Ratio) => ratio ? percentFormat.format(ratio[0] / ratio[1]) : "Unavailable";
const parameters = (values: Record<string, number>) =>
  Object.entries(values).map(([name, value]) => `${name.replace(/_/g, " ")} ${value}`).join(" · ");

export function WalkForwardReport({ id, onOpen }: { id: string; onOpen: (id: string) => void }) {
  const [report, setReport] = useState<Report>();
  const [error, setError] = useState("");
  useEffect(() => {
    let active = true;
    void invoke<Report>("walk_forward_result", { id }).then(
      value => { if (active) setReport(value); },
      reason => { if (active) setError(typeof reason === "string" ? reason : "Could not read the walk-forward result."); },
    );
    return () => { active = false; };
  }, [id]);

  return <section className="decision-inspector" aria-label="Walk-forward result">
    <h4>Walk-forward result</h4>
    <code style={{ overflowWrap: "anywhere" }}>{id}</code>
    {!report && <p role="status">{error || "Loading walk-forward result…"}</p>}
    {report && <>
      <p>{report.folds.length} folds · Separate held-out windows · UTC</p>
      {report.config.train_bars > report.config.test_bars && <p>
        Successive training windows overlap by {report.config.train_bars - report.config.test_bars} source candles before availability filtering.
      </p>}
      <div className="decision-inspector__table">
        <table aria-label="Walk-forward folds">
          <thead><tr>
            <th scope="col">Fold</th><th scope="col">Training period</th><th scope="col">Held-out period</th>
            <th scope="col">Selected parameters</th><th scope="col">Held-out return</th>
          </tr></thead>
          <tbody>{report.folds.map(fold => <tr key={fold.fold}>
            <th scope="row">{fold.fold}</th>
            <td>{utc.format(fold.startMs)} to {utc.format(fold.cutoffMs)}
              <div>{fold.trainBars} candles · {fold.trainGaps} gaps · {fold.trainExcluded} excluded</div>
              <details><summary>Training trials</summary>
                <ul>{fold.trainingTrials.map(trial => <li key={trial.result}>
                  <Button onClick={() => onOpen(trial.result)}>{parameters(trial.parameters)} · {percent(trial.netReturn)}</Button>
                </li>)}</ul>
              </details>
            </td>
            <td>{utc.format(fold.cutoffMs)} to {utc.format(fold.endMs)}
              <div>{fold.testBars} candles · {fold.testGaps} gaps · {fold.testExcluded} excluded</div>
            </td>
            <td>{parameters(fold.selectedParameters)}</td>
            <td>{percent(fold.testNetReturn)}
              <div><Button onClick={() => onOpen(fold.testResult)}>Open held-out result</Button></div>
            </td>
          </tr>)}</tbody>
        </table>
      </div>
    </>}
  </section>;
}
