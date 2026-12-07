import { useEffect, useRef, useState } from "react";
import { Button, Panel, StatusMessage, TextField } from "@quanta/desktop/ui";
import type { StrategyKind } from "./StrategyVersions";
import { buildWizardDraft, type StructuredExample, type WizardDraft, type WizardInput } from "./strategyWizard";
import "./strategyWizard.css";

export function StrategyWizard({ example, onCancel, onCreate }: {
  example: StructuredExample;
  onCancel: () => void;
  onCreate: (draft: WizardDraft) => void;
}) {
  const [step, setStep] = useState<"type" | "settings" | "review">("type");
  const [kind, setKind] = useState<StrategyKind>("structured");
  const [input, setInput] = useState<WizardInput>({ strategyId: "", fast: "3", slow: "6", quantity: "1000000", lookback: "1" });
  const [error, setError] = useState("");
  const [draft, setDraft] = useState<WizardDraft>();
  const typeField = useRef<HTMLSelectElement>(null);
  const idField = useRef<HTMLInputElement>(null);
  const review = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (step === "type") typeField.current?.focus();
    else if (step === "settings") idField.current?.focus();
    else review.current?.focus();
  }, [step]);

  function set(field: keyof WizardInput, value: string) {
    setError("");
    setInput(current => ({ ...current, [field]: value }));
  }

  function submit() {
    if (step === "type") setStep("settings");
    else if (step === "settings") {
      try {
        setDraft(buildWizardDraft(kind, input, example));
        setStep("review");
      } catch (error) {
        setError(error instanceof Error ? error.message : "Check the strategy settings.");
      }
    } else if (draft) onCreate(draft);
  }

  return <Panel heading="New strategy" className="strategy-wizard">
    <form onSubmit={event => { event.preventDefault(); submit(); }}>
      {step === "type" && <div className="strategy-wizard__fields">
        <label>Strategy type <select ref={typeField} className="quanta-input" value={kind}
          onChange={event => setKind(event.target.value as StrategyKind)}>
          <option value="structured">Rules and graph</option>
          <option value="programmatic">Python source</option>
        </select></label>
        <p>{kind === "structured" ? "Start with a moving-average crossover and RSI filter."
          : "Start with a Python function that abstains until you add a decision."}</p>
      </div>}
      {step === "settings" && <div className="strategy-wizard__fields">
        <TextField ref={idField} label="Strategy ID" value={input.strategyId} onChange={event => set("strategyId", event.target.value)}
          hint="Use lowercase letters, digits, hyphens or underscores. Start with a letter." />
        {kind === "structured" ? <>
          <TextField label="Short period" inputMode="numeric" value={input.fast} onChange={event => set("fast", event.target.value)} />
          <TextField label="Long period" inputMode="numeric" value={input.slow} onChange={event => set("slow", event.target.value)} />
          <TextField label="Order size in base atoms" inputMode="numeric" value={input.quantity}
            onChange={event => set("quantity", event.target.value)} hint="100,000,000 atoms equal one base unit." />
        </> : <TextField label="Lookback bars" inputMode="numeric" value={input.lookback}
          onChange={event => set("lookback", event.target.value)} />}
        {error && <StatusMessage tone="danger" urgent>{error}</StatusMessage>}
      </div>}
      {step === "review" && <div tabIndex={-1} ref={review}>
        <dl className="strategy-wizard__review">
          <dt>Strategy</dt><dd>{input.strategyId}</dd>
          <dt>Market data</dt><dd>Historical spot, one-minute candles</dd>
          {kind === "structured" ? <>
            <dt>Moving-average periods</dt><dd>{input.fast} and {input.slow} bars</dd>
            <dt>Order size</dt><dd>{Number(input.quantity).toLocaleString()} base atoms</dd>
          </> : <><dt>Lookback</dt><dd>{Number(input.lookback)} {Number(input.lookback) === 1 ? "bar" : "bars"}</dd></>}
        </dl>
      </div>}
      <div className="strategy-wizard__actions">
        <Button onClick={onCancel}>Cancel</Button>
        {step !== "type" && <Button onClick={() => { setError(""); setStep(step === "review" ? "settings" : "type"); }}>Back</Button>}
        <Button type="submit" tone="primary">{step === "review" ? "Create draft" : step === "settings" ? "Review draft" : "Continue"}</Button>
      </div>
    </form>
  </Panel>;
}
