import { invoke } from "@tauri-apps/api/core";
import { Button } from "@quanta/desktop/ui";
import { useState } from "react";

export type PartitionRole = "train" | "validation" | "test";
export const partitionLabels: Record<PartitionRole, string> = {
  train: "Train", validation: "Validation", test: "Test",
};

type PartitionReport = {
  partitions: {
    role: PartitionRole;
    id: string;
    firstOpenMs: number;
    endMs: number | null;
    rows: number;
    excluded: number;
  }[];
};

const utc = new Intl.DateTimeFormat(undefined, {
  dateStyle: "short", timeStyle: "short", timeZone: "UTC",
});

function readUtc(input: string): number {
  const value = input.trim().replace(" ", "T");
  if (!/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(:\d{2})?$/.test(value)) return NaN;
  const timestamp = value.length === 16 ? `${value}:00` : value;
  const ms = Date.parse(`${timestamp}Z`);
  return Number.isFinite(ms) && new Date(ms).toISOString().startsWith(timestamp) ? ms : NaN;
}

export function DatasetPartitions({ id, timeframeMs, refresh }: {
  id: string;
  timeframeMs: number;
  refresh: () => void;
}) {
  const [validation, setValidation] = useState("");
  const [test, setTest] = useState("");
  const [report, setReport] = useState<PartitionReport>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const validationStartMs = readUtc(validation);
  const testStartMs = readUtc(test);
  const ready = Number.isSafeInteger(validationStartMs) && Number.isSafeInteger(testStartMs)
    && validationStartMs > 0 && validationStartMs < testStartMs
    && validationStartMs % timeframeMs === 0 && testStartMs % timeframeMs === 0;

  async function partition() {
    setBusy(true);
    setReport(undefined);
    setError("");
    try {
      setReport(await invoke<PartitionReport>("partition_dataset", { id, validationStartMs, testStartMs }));
      refresh();
    } catch (reason) {
      setError(typeof reason === "string" ? reason : "Could not create dataset partitions.");
    } finally {
      setBusy(false);
    }
  }

  return <details>
    <summary>Chronological partitions</summary>
    <form onSubmit={event => { event.preventDefault(); if (ready && !busy) void partition(); }}>
      <p>Choose two UTC boundaries aligned with the source candles. Search uses the train partition.</p>
      <label>Validation start (UTC) <input placeholder="YYYY-MM-DD HH:mm" maxLength={19} value={validation}
        disabled={busy} onChange={event => { setValidation(event.currentTarget.value); setReport(undefined); setError(""); }} /></label>
      <label>Test start (UTC) <input placeholder="YYYY-MM-DD HH:mm" maxLength={19} value={test}
        disabled={busy} onChange={event => { setTest(event.currentTarget.value); setReport(undefined); setError(""); }} /></label>
      <Button type="submit" disabled={!ready} busy={busy}>Create partitions</Button>
    </form>
    {error && <p role="status">{error}</p>}
    {report && <ul aria-label="Published dataset partitions">
      {report.partitions.map(part => <li key={part.role}>
        <strong>{partitionLabels[part.role]}</strong> · {part.rows.toLocaleString()} candles
        {part.excluded > 0 && ` · ${part.excluded.toLocaleString()} excluded`}
        <div>{utc.format(part.firstOpenMs)} UTC {part.endMs === null ? "through source end" : `to ${utc.format(part.endMs)} UTC`}</div>
        <code style={{ overflowWrap: "anywhere" }}>{part.id}</code>
      </li>)}
    </ul>}
  </details>;
}
