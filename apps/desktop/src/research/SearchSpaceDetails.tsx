import { invoke } from "@tauri-apps/api/core";
import { Button } from "@quanta/desktop/ui";
import { useState } from "react";

const initial = JSON.stringify({
  version: 1,
  parameters: { period: { min: 10, max: 30, step: 10 }, fee_bps: { values: [0, 10] } },
  constraints: [],
}, null, 2);

type Validation = {
  valid: true; spaceId: string; combinations: number; eligible: number;
  first: Record<string, number> | null;
} | { valid: false; error: string };

export type SearchMode = "net_return" | "return_drawdown" | "worst_window_return";
export type SampledSearchRequest = { trials: number; seed: number } &
  ({ method: "random" } | { method: "optuna"; mode: SearchMode });

export function SearchSpaceDetails({ disabled, onSearch }: {
  disabled: boolean;
  onSearch: (space: string, sample?: SampledSearchRequest) => void;
}) {
  const [input, setInput] = useState(initial);
  const [response, setResponse] = useState<{ input: string; validation: Validation }>();
  const [busy, setBusy] = useState(false);
  const [trials, setTrials] = useState(3);
  const [seed, setSeed] = useState(42);
  const [mode, setMode] = useState<SearchMode>("net_return");
  const validation = response?.input === input ? response.validation : undefined;
  const maxTrials = validation?.valid ? Math.min(validation.eligible, 16) : 0;
  const sampleValid = Number.isInteger(trials) && trials >= 1 && trials <= maxTrials
    && Number.isInteger(seed) && seed >= 0 && seed <= 4294967295;
  async function validate() {
    setBusy(true);
    setResponse(undefined);
    try {
      setResponse({ input, validation: await invoke<Validation>("validate_experiment_search_space", { input }) });
    } catch (error) {
      setResponse({ input, validation: { valid: false, error: typeof error === "string" ? error : "Could not verify the search space." } });
    } finally {
      setBusy(false);
    }
  }
  return <details>
    <summary>Parameter search space</summary>
    <p>Use integer lists or ranges for period, fee, slippage, stop and target. Constraints compare declared parameters or integer values.</p>
    <label>Search space JSON <textarea value={input} onChange={event => setInput(event.currentTarget.value)}
      rows={9} cols={40} spellCheck={false} style={{ display: "block", maxWidth: "100%" }} /></label>
    <Button busy={busy} onClick={() => void validate()}>Validate search space</Button>
    {validation && <div role="status">
      {validation.valid ? <>
        <p>{validation.eligible.toLocaleString()} eligible of {validation.combinations.toLocaleString()} combinations.</p>
        <p>Space ID <code title={validation.spaceId}>{validation.spaceId.slice(0, 12)}</code></p>
        {validation.first && <p>First eligible candidate <code>{JSON.stringify(validation.first)}</code></p>}
        {validation.eligible > 16 && <p>One grid submission can contain up to 16 eligible candidates.</p>}
        {validation.eligible > 0 && validation.eligible <= 16 && <Button disabled={disabled}
          onClick={() => onSearch(input)}>Queue exhaustive grid</Button>}
        {maxTrials > 0 && <fieldset>
          <legend>Sampled search</legend>
          <label>Trials <input type="number" min={1} max={maxTrials} value={Number.isNaN(trials) ? "" : trials}
            onChange={event => setTrials(event.currentTarget.valueAsNumber)} /></label>
          <label>Seed <input type="number" min={0} max={4294967295} value={Number.isNaN(seed) ? "" : seed}
            onChange={event => setSeed(event.currentTarget.valueAsNumber)} /></label>
          <Button disabled={disabled || !sampleValid} onClick={() => onSearch(input, { method: "random", trials, seed })}>
            Queue random search
          </Button>
          <label>Optuna objectives <select value={mode}
            onChange={event => setMode(event.currentTarget.value as SearchMode)}>
            <option value="net_return">Maximize net return</option>
            <option value="return_drawdown">Maximize return and minimize drawdown</option>
            <option value="worst_window_return">Maximize worst-third return</option>
          </select></label>
          <Button disabled={disabled || !sampleValid}
            onClick={() => onSearch(input, { method: "optuna", mode, trials, seed })}>
            Queue Optuna search
          </Button>
          {mode === "worst_window_return" && <p>Optuna scores the lowest return across three chronological windows of the same replay.</p>}
        </fieldset>}
      </> : <p>{validation.error}</p>}
    </div>}
  </details>;
}
