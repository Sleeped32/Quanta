import { invoke, isTauri } from "@tauri-apps/api/core";
import { Button } from "@quanta/desktop/ui";
import { useState } from "react";

const fields = [
  { key: "seed", label: "Seed", initial: "7", min: 0, max: 4_294_967_295 },
  { key: "candles", label: "One-minute candles", initial: "240", min: 1, max: 10_000 },
  { key: "startPriceCents", label: "Starting price (USD cents)", initial: "10000", min: 1, max: 100_000_000 },
  { key: "trendBps", label: "Total trend (bps)", initial: "500", min: -9_000, max: 20_000 },
  { key: "volatilityBps", label: "Volatility (bps)", initial: "200", min: 0, max: 2_500 },
] as const;

type Setting = (typeof fields)[number]["key"];

export function SyntheticScenario({ onCreated }: { onCreated: () => void }) {
  const [settings, setSettings] = useState(() => Object.fromEntries(
    fields.map(field => [field.key, field.initial]),
  ) as Record<Setting, string>);
  const [busy, setBusy] = useState(false);
  const [status, setStatus] = useState("");
  const valid = fields.every(({ key, min, max }) => {
    const value = Number(settings[key]);
    return settings[key] !== "" && Number.isInteger(value) && value >= min && value <= max;
  });

  async function generate() {
    setBusy(true);
    setStatus("");
    try {
      const values = Object.fromEntries(fields.map(({ key }) => [key, Number(settings[key])]));
      const id = await invoke<string>("generate_synthetic_dataset", { settings: values });
      setStatus(`Synthetic dataset ${id.slice(0, 12)} is in the dataset library.`);
      onCreated();
    } catch (reason) {
      setStatus(typeof reason === "string" ? reason : "Could not generate the synthetic dataset.");
    } finally {
      setBusy(false);
    }
  }

  return <details>
    <summary>Generate synthetic market</summary>
    <div className="appearance-fields">
      {fields.map(({ key, label, min, max }) => <label key={key}>{label}{" "}
        <input type="number" min={min} max={max} value={settings[key]} disabled={busy}
          onChange={event => {
            const value = event.currentTarget.value;
            setSettings(current => ({ ...current, [key]: value }));
          }} />
      </label>)}
      <Button busy={busy} disabled={!isTauri() || !valid || busy}
        onClick={() => void generate()}>Generate dataset</Button>
    </div>
    {status && <p role="status">{status}</p>}
  </details>;
}
