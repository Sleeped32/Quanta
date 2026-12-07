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

export function SearchSpaceDetails({ disabled, onGrid }: { disabled: boolean; onGrid: (space: string) => void }) {
  const [input, setInput] = useState(initial);
  const [response, setResponse] = useState<{ input: string; validation: Validation }>();
  const [busy, setBusy] = useState(false);
  const validation = response?.input === input ? response.validation : undefined;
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
          onClick={() => onGrid(input)}>Queue exhaustive grid</Button>}
      </> : <p>{validation.error}</p>}
    </div>}
  </details>;
}
