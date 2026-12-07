import { invoke } from "@tauri-apps/api/core";
import { Button } from "@quanta/desktop/ui";
import { useState } from "react";
import type { ExperimentJob, StudyKind } from "./ExperimentQueueDetails";
import "./decisionInspector.css";

type Link = { id: number; state: string; resultId: string | null; retryOf: number | null; recovery: "pending" | "checkpoint" | "replay" | null };
type Data = {
  id: string; status: "verified" | "unavailable"; instrument?: string; venue?: string;
  rows?: number; timeframeMs?: number; candleSha256?: string; artifactSha256?: string;
  parentId?: string | null; role?: string | null;
};
type Strategy = { id: string; status: "verified" | "unavailable"; strategyId?: string; compiledRevision?: string };
type Artifact = {
  id: string; status: "verified" | "unavailable"; version?: number; engine?: string | null;
  engineSha256?: string | null; strategyRevision?: string | null; metricRegistryVersion?: number | null;
  children?: { label: string; id: string }[];
};
type Lineage = {
  job: Link & { createdAt: number; startedAt: number | null; finishedAt: number | null; wallSeconds: number; addressSpaceMib: number };
  ancestors: Link[]; retries: Link[]; partialAncestors: boolean; partialRetries: boolean;
  batch: { id: number; kind: string; seed: number | null; spaceId: string | null; trials: Link[] } | null;
  template: { id: number; name: string; sourceJob: number } | null;
  trialParameters: Record<string, number> | null;
  workflow: StudyKind | null;
  inputs: Record<string, string | number>;
  datasets: Data[]; strategies: Strategy[]; artifact: Artifact | null;
};

const time = new Intl.DateTimeFormat(undefined, { dateStyle: "short", timeStyle: "medium", timeZone: "UTC" });
const date = (seconds: number | null) => seconds === null ? "—" : time.format(seconds * 1000);
const Code = ({ value }: { value: string }) => <code style={{ overflowWrap: "anywhere" }}>{value}</code>;
const inputLabels: Record<string, string> = {
  strategy: "Strategy", engine: "Replay engine", initial_cash: "Starting quote cash", period: "Period",
  fee_bps: "Fee (bps)", slippage_bps: "Slippage (bps)", stop_bps: "Stop (bps)", target_bps: "Target (bps)",
};

export function ExperimentLineageDetails({ jobs, onOpen, onOpenStudy }: {
  jobs: ExperimentJob[]; onOpen: (id: string) => void; onOpenStudy: (kind: StudyKind, id: string) => void;
}) {
  const [input, setInput] = useState<string>();
  const [lineage, setLineage] = useState<Lineage>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const value = input ?? jobs[0]?.id ?? "";
  const jobId = Number(value);
  const valid = Number.isInteger(jobId) && jobId > 0 && jobId <= 4294967295;

  async function inspect(id: number) {
    setInput(String(id));
    setBusy(true);
    setLineage(undefined);
    setError("");
    try {
      setLineage(await invoke<Lineage>("experiment_lineage", { id }));
    } catch (reason) {
      setError(typeof reason === "string" ? reason : "Could not inspect the experiment.");
    } finally {
      setBusy(false);
    }
  }

  const linkList = (links: Link[]) => <ul>{links.map(link => <li key={link.id}>
    <Button onClick={() => void inspect(link.id)}>Inspect job {link.id}</Button> · {link.state}
  </li>)}</ul>;

  return <details className="decision-inspector">
    <summary>Experiment lineage</summary>
    <form onSubmit={event => { event.preventDefault(); if (valid && !busy) void inspect(jobId); }}>
      <label>Experiment job ID <input type="number" min={1} max={4294967295} value={value}
        disabled={busy} onChange={event => { setInput(event.currentTarget.value); setLineage(undefined); setError(""); }} /></label>
      <Button type="submit" disabled={!valid} busy={busy}>Inspect lineage</Button>
    </form>
    {error && <p role="status">{error}</p>}
    {lineage && <>
      <p role="status">Job {lineage.job.id} · {lineage.job.state} · {lineage.job.wallSeconds} seconds · {lineage.job.addressSpaceMib} MiB</p>
      {lineage.job.recovery && <p>{lineage.job.recovery === "checkpoint" ? "Recovered from a compatible checkpoint"
        : lineage.job.recovery === "replay" ? "Recovered by replaying the pinned inputs" : "Recovery attempt"}.</p>}
      <p>Queued {date(lineage.job.createdAt)} · Started {date(lineage.job.startedAt)} · Finished {date(lineage.job.finishedAt)} UTC</p>
      {lineage.ancestors.length > 0 && <details open><summary>Previous attempts</summary>{linkList(lineage.ancestors)}
        {lineage.partialAncestors && <p>Inspect the oldest listed attempt for earlier links.</p>}</details>}
      {lineage.retries.length > 0 && <details><summary>Retries</summary>{linkList(lineage.retries)}
        {lineage.partialRetries && <p>Showing the first 32 retries.</p>}</details>}
      {lineage.batch && <details><summary>Batch {lineage.batch.id} · {lineage.batch.kind}</summary>
        {lineage.batch.seed !== null && <p>Seed {lineage.batch.seed}</p>}
        {lineage.batch.spaceId && <p>Search space <Code value={lineage.batch.spaceId} /></p>}
        {linkList(lineage.batch.trials)}
      </details>}
      {lineage.template && <p>Template {lineage.template.name} · <Button
        onClick={() => void inspect(lineage.template!.sourceJob)}>Inspect template source job</Button></p>}
      <details><summary>Input settings</summary><dl>
        {Object.entries({ ...lineage.inputs, ...lineage.trialParameters }).map(([name, setting]) =>
          <div key={name}><dt>{inputLabels[name] ?? name.replace(/_/g, " ")}</dt><dd>{setting}</dd></div>)}
      </dl></details>
      {lineage.datasets.length > 0 && <details open><summary>Dataset ancestry</summary>
        <ol>{lineage.datasets.map(dataset => <li key={dataset.id}>
          <Code value={dataset.id} />
          {dataset.status === "verified" ? <><div>{dataset.instrument} · {dataset.venue} · {dataset.rows} candles
            {dataset.role && ` · ${dataset.role}`}</div>
            {dataset.candleSha256 && <div>Candles <Code value={dataset.candleSha256} /></div>}
            {dataset.artifactSha256 && <div>Parquet <Code value={dataset.artifactSha256} /></div>}
          </> : <div>Manifest unavailable</div>}
        </li>)}</ol>
      </details>}
      {lineage.strategies.length > 0 && <details><summary>Published strategy ancestry</summary>
        <ol>{lineage.strategies.map(strategy => <li key={strategy.id}><Code value={strategy.id} />
          {strategy.compiledRevision ? <div>Compiled revision <Code value={strategy.compiledRevision} /></div>
            : <div>Revision unavailable</div>}</li>)}</ol>
      </details>}
      {lineage.artifact && <details open><summary>Saved artifact · {lineage.artifact.status}</summary>
        <Code value={lineage.artifact.id} />
        {lineage.artifact.status === "verified" && <>
          <div><Button onClick={() => {
            if (lineage.artifact) {
              if (lineage.workflow) onOpenStudy(lineage.workflow, lineage.artifact.id);
              else onOpen(lineage.artifact.id);
            }
          }}>Open saved result</Button></div>
          {lineage.artifact.engineSha256 && <div>Engine build <Code value={lineage.artifact.engineSha256} /></div>}
          {lineage.artifact.strategyRevision && <div>Strategy revision <Code value={lineage.artifact.strategyRevision} /></div>}
          {lineage.artifact.metricRegistryVersion && <div>Metric registry {lineage.artifact.metricRegistryVersion}</div>}
          {lineage.artifact.children?.length ? <ul>{lineage.artifact.children.map((child, index) =>
            <li key={`${child.id}:${index}`}><Button onClick={() => onOpen(child.id)}>Open {child.label} replay</Button></li>)}</ul> : null}
        </>}
      </details>}
    </>}
  </details>;
}
