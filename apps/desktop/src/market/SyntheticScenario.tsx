import { invoke, isTauri } from "@tauri-apps/api/core";
import { Button } from "@quanta/desktop/ui";
import { useEffect, useState } from "react";
import { initialRegimes, prepareRegimes, ScenarioRegimes } from "./ScenarioRegimes";

const fields = [
  { key: "seed", label: "Seed", initial: "7", min: 0, max: 4_294_967_295 },
  { key: "candles", label: "One-minute candles", initial: "240", min: 1, max: 10_000 },
  { key: "startPriceCents", label: "Starting price (USD cents)", initial: "10000", min: 1, max: 100_000_000 },
  { key: "trendBps", label: "Total trend (bps)", initial: "500", min: -9_000, max: 20_000 },
  { key: "volatilityBps", label: "Volatility (bps)", initial: "200", min: 0, max: 2_500 },
] as const;

type Setting = (typeof fields)[number]["key"];
type ScenarioTemplate = {
  id: string; name: string; version: number; description: string; settings: Record<Setting, number>;
};

function customSettings(): Record<Setting, string> {
  return Object.fromEntries(fields.map(field => [field.key, field.initial])) as Record<Setting, string>;
}

export function SyntheticScenario({ onCreated }: { onCreated: () => void }) {
  const [settings, setSettings] = useState(customSettings);
  const [expanded, setExpanded] = useState(false);
  const [templates, setTemplates] = useState<ScenarioTemplate[]>();
  const [templateId, setTemplateId] = useState("");
  const [templateError, setTemplateError] = useState("");
  const selectedTemplate = templates?.find(template => template.id === templateId);
  const [busy, setBusy] = useState(false);
  const [status, setStatus] = useState("");
  const [compound, setCompound] = useState(false);
  const [regimes, setRegimes] = useState(initialRegimes);
  const prepared = compound ? prepareRegimes(regimes) : undefined;
  const activeFields = compound ? fields.filter(({ key }) => key === "seed" || key === "startPriceCents") : fields;
  const valid = (!compound || prepared !== undefined) && activeFields.every(({ key, min, max }) => {
    const value = Number(settings[key]);
    return settings[key] !== "" && Number.isInteger(value) && value >= min && value <= max;
  });

  useEffect(() => {
    if (!expanded || templates !== undefined || !isTauri()) return;
    let active = true;
    void invoke<ScenarioTemplate[]>("list_synthetic_scenario_templates").then(rows => {
      if (!active) return;
      setTemplates(rows);
      setTemplateError("");
    }, () => {
      if (active) setTemplateError("Could not load scenario templates.");
    });
    return () => { active = false; };
  }, [expanded, templates]);

  function applyTemplate(id: string) {
    setTemplateId(id);
    setCompound(false);
    setStatus("");
    const template = templates?.find(item => item.id === id);
    setSettings(template ? Object.fromEntries(fields.map(({ key }) =>
      [key, String(template.settings[key])])) as Record<Setting, string> : customSettings());
  }

  async function generate() {
    setBusy(true);
    setStatus("");
    try {
      const values = Object.fromEntries(fields.map(({ key }) => [key, Number(settings[key])]));
      const scenario = prepared ? { ...values, ...prepared, trendBps: 0, volatilityBps: 0 } : values;
      const id = await invoke<string>("generate_synthetic_dataset", { settings: scenario, templateId: templateId || null });
      setStatus(`Synthetic dataset ${id.slice(0, 12)} is in the dataset library.`);
      onCreated();
    } catch (reason) {
      setStatus(typeof reason === "string" ? reason : "Could not generate the synthetic dataset.");
    } finally {
      setBusy(false);
    }
  }

  return <details onToggle={event => setExpanded(event.currentTarget.open)}>
    <summary>Generate synthetic market</summary>
    <label>Scenario template <select value={templateId} disabled={busy || !templates?.length}
      onChange={event => applyTemplate(event.currentTarget.value)}>
      <option value="">Custom scenario</option>
      {templates?.map(template => <option key={template.id} value={template.id}>{template.name}</option>)}
    </select></label>
    {selectedTemplate && <p>{selectedTemplate.description}</p>}
    {templateError && <p role="status">{templateError}</p>}
    <div>
      <label><input type="checkbox" checked={compound} disabled={busy}
        onChange={event => setCompound(event.currentTarget.checked)} /> Compound regimes</label>
    </div>
    <div className="appearance-fields">
      {activeFields.map(({ key, label, min, max }) => <label key={key}>{label}{" "}
        <input type="number" min={min} max={max} value={settings[key]} disabled={busy}
          onChange={event => {
            const value = event.currentTarget.value;
            setSettings(current => ({ ...current, [key]: value }));
          }} />
      </label>)}
    </div>
    {compound && <>
      <ScenarioRegimes regimes={regimes} disabled={busy} onChange={setRegimes} />
      <p role="status">{prepared ? `${prepared.candles} one-minute candles` : "Enter valid settings for up to 10,000 candles."}</p>
    </>}
    <Button busy={busy} disabled={!isTauri() || !valid || busy}
      onClick={() => void generate()}>Generate dataset</Button>
    {status && <p role="status">{status}</p>}
  </details>;
}

export function VerifyScenarioSeed({ id }: { id: string }) {
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");

  async function verify() {
    setBusy(true);
    setNotice("");
    try {
      const report = await invoke<{ seed: number; generatorVersion: number }>("verify_synthetic_dataset_seed", { id });
      setNotice(`Seed ${report.seed} reproduced dataset ${id.slice(0, 12)} with generator version ${report.generatorVersion}.`);
    } catch (reason) {
      setNotice(typeof reason === "string" ? reason : "Could not verify the scenario seed.");
    } finally {
      setBusy(false);
    }
  }

  return <div>
    <Button busy={busy} disabled={busy} onClick={() => void verify()}>Verify scenario seed</Button>
    {notice && <p role="status">{notice}</p>}
  </div>;
}
