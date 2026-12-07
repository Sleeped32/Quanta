import { Button } from "@quanta/desktop/ui";
import { useState } from "react";

type Dataset = { id: string; instrument: string; rows: number };
type Selection = Pick<Dataset, "id" | "instrument">;

const maxBatch = 16;

export function BatchBacktests({ datasets, disabled, onRun }: {
  datasets: Dataset[]; disabled: boolean; onRun: (datasets: string[]) => void;
}) {
  const [selected, setSelected] = useState<Selection[]>([]);
  const elsewhere = selected.filter(choice => !datasets.some(dataset => dataset.id === choice.id));
  return <details>
    <summary>Batch backtest</summary>
    <p>Use the current strategy, engine and budgets for every selected dataset.</p>
    <fieldset style={{ maxHeight: "12rem", overflow: "auto" }}>
      <legend>Dataset versions</legend>
      {datasets.map(dataset => {
        const checked = selected.some(value => value.id === dataset.id);
        return <div key={dataset.id}><label>
          <input type="checkbox" checked={checked} disabled={disabled || (!checked && selected.length >= maxBatch)}
            onChange={event => {
              const enable = event.currentTarget.checked;
              setSelected(values => enable ? [...values, { id: dataset.id, instrument: dataset.instrument }]
                : values.filter(value => value.id !== dataset.id));
            }} />
          {dataset.instrument} · {dataset.rows.toLocaleString()} candles · {dataset.id.slice(0, 10)}
        </label></div>;
      })}
    </fieldset>
    {elsewhere.map(choice => <Button key={choice.id} disabled={disabled}
      onClick={() => setSelected(values => values.filter(value => value.id !== choice.id))}>
      Remove {choice.instrument} · {choice.id.slice(0, 10)}
    </Button>)}
    <p>{selected.length} of {maxBatch} dataset versions selected.</p>
    {selected.length > 0 && <Button onClick={() => setSelected([])} disabled={disabled}>Clear batch selection</Button>}
    <Button disabled={disabled || selected.length < 2} onClick={() => onRun(selected.map(dataset => dataset.id))}>
      Queue batch
    </Button>
  </details>;
}
