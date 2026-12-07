import { invoke } from "@tauri-apps/api/core";
import { Button } from "@quanta/desktop/ui";
import { useEffect, useState } from "react";
import type { ExperimentJob, StudyKind } from "./ExperimentQueueDetails";
import "./decisionInspector.css";

type Template = {
  id: number; name: string; sourceJob: number; datasetId: string | null;
  workflow: StudyKind | null; wallSeconds: number; addressSpaceMib: number;
};

const labels: Record<StudyKind, string> = {
  walk_forward: "Walk-forward", component_ablation: "Component ablation", execution_cost: "Execution-cost sensitivity",
};

export function ExperimentTemplates({ jobs, datasetId, onQueued }: {
  jobs: ExperimentJob[];
  datasetId: string;
  onQueued?: (id: number) => void;
}) {
  const [jobInput, setJobInput] = useState<string>();
  const [name, setName] = useState("");
  const [useCurrent, setUseCurrent] = useState(false);
  const [templates, setTemplates] = useState<Template[]>([]);
  const [opened, setOpened] = useState(false);
  const [offset, setOffset] = useState(0);
  const [revision, setRevision] = useState(0);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const value = jobInput ?? jobs[0]?.id ?? "";
  const job = Number(value);
  const valid = Number.isInteger(job) && job > 0 && job <= 4294967295 && name.trim().length > 0;

  useEffect(() => {
    if (!opened) return;
    let active = true;
    void invoke<Template[]>("list_experiment_templates", { offset }).then(
      result => { if (active) setTemplates(result); },
      () => { if (active) setMessage("Could not load experiment templates."); },
    );
    return () => { active = false; };
  }, [opened, offset, revision]);

  async function save() {
    setBusy(true);
    setMessage("");
    try {
      await invoke<number>("save_experiment_template", { job, name });
      setName("");
      setOffset(0);
      setRevision(current => current + 1);
      setMessage("Experiment template saved.");
    } catch (reason) {
      setMessage(typeof reason === "string" ? reason : "Could not save the experiment template.");
    } finally {
      setBusy(false);
    }
  }

  async function run(id: number) {
    setBusy(true);
    setMessage("");
    try {
      const queued = await invoke<number>("run_experiment_template", { id, dataset: useCurrent ? datasetId : undefined });
      onQueued?.(queued);
      setMessage(`Experiment ${queued} queued from template.`);
    } catch (reason) {
      setMessage(typeof reason === "string" ? reason : "Could not queue the experiment template.");
    } finally {
      setBusy(false);
    }
  }

  return <details className="decision-inspector" onToggle={event => setOpened(event.currentTarget.open)}>
    <summary>Experiment templates</summary>
    <form onSubmit={event => { event.preventDefault(); if (valid && !busy) void save(); }}>
      <label>Source job ID <input type="number" min={1} max={4294967295} value={value} disabled={busy}
        onChange={event => setJobInput(event.currentTarget.value)} /></label>
      <label>Template name <input maxLength={80} value={name} disabled={busy}
        onChange={event => setName(event.currentTarget.value)} /></label>
      <Button type="submit" disabled={!valid} busy={busy}>Save template</Button>
    </form>
    <p role="status">{message}</p>
    {templates.length > 0 && <>
      {datasetId && <label><input type="checkbox" checked={useCurrent} disabled={busy}
        onChange={event => setUseCurrent(event.currentTarget.checked)} /> Use the current dataset when running a template</label>}
      <ul>{templates.map(template => <li key={template.id}>
        <strong>{template.name}</strong> · {template.workflow ? labels[template.workflow] : "Backtest"} · Job {template.sourceJob}
        <div>{template.wallSeconds} seconds · {template.addressSpaceMib} MiB
          {template.datasetId && <> · Dataset <code title={template.datasetId}>{template.datasetId.slice(0, 10)}</code></>}</div>
        <Button disabled={busy || (useCurrent && !datasetId)} onClick={() => void run(template.id)}>Run template</Button>
      </li>)}</ul>
    </>}
    {offset > 0 && <Button disabled={busy} onClick={() => setOffset(page => page - 25)}>Previous templates</Button>}
    {templates.length === 25 && <Button disabled={busy} onClick={() => setOffset(page => page + 25)}>More templates</Button>}
  </details>;
}
