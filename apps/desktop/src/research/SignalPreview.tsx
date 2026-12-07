import { invoke, isTauri } from "@tauri-apps/api/core";
import { useEffect, useRef, useState } from "react";
import { Button } from "@quanta/desktop/ui";
import { library, libraryError } from "./StrategyVersions";
import "./signalPreview.css";

type PreviewValue = string | boolean | null;
type Observation = {
  open_ms: number; available_ms: number;
  state: "late" | "unavailable" | "value";
  value: PreviewValue; inputs: Record<string, PreviewValue>;
};
type PreviewPage = { node: string; output: string; truncated: boolean; offset: number; total: number; rows: Observation[] };
type Dataset = { id: string; instrument: string; rows: number };
const pageSize = 120;
const time = (ms: number) => new Date(ms).toISOString();
const display = (value: PreviewValue) => value === null ? "Unavailable" : String(value);

function SignalTimeline({ rows, selected, select }: { rows: Observation[]; selected: number; select: (index: number) => void }) {
  const surface = useRef<HTMLCanvasElement>(null);
  useEffect(() => {
    const canvas = surface.current;
    const context = canvas?.getContext("2d");
    if (!canvas || !context) return;
    const { width, height } = canvas;
    const padding = 12;
    const values = rows.map(row => row.value === null ? null : Number(row.value));
    const known = values.filter((value): value is number => value !== null);
    const minimum = rows.some(row => typeof row.value === "boolean") ? 0 : Math.min(...known);
    const maximum = rows.some(row => typeof row.value === "boolean") ? 1 : Math.max(...known);
    const x = (index: number) => padding + index / Math.max(1, rows.length - 1) * (width - padding * 2);
    const y = (value: number) => maximum === minimum ? height / 2
      : height - padding - (value - minimum) / (maximum - minimum) * (height - padding * 2);
    const styles = getComputedStyle(canvas);
    context.clearRect(0, 0, width, height);
    context.strokeStyle = styles.getPropertyValue("--quanta-text-muted");
    context.beginPath();
    context.moveTo(x(selected), 0);
    context.lineTo(x(selected), height);
    context.stroke();
    context.lineWidth = 2;
    context.strokeStyle = context.fillStyle = styles.getPropertyValue("--quanta-accent");
    context.beginPath();
    values.forEach((value, index) => {
      if (value === null) return;
      if (index === 0 || values[index - 1] === null) context.moveTo(x(index), y(value));
      else context.lineTo(x(index), y(value));
    });
    context.stroke();
    values.forEach((value, index) => {
      if (value !== null) context.fillRect(x(index) - 2, y(value) - 2, 4, 4);
    });
  }, [rows, selected]);

  return <canvas ref={surface} className="signal-preview__timeline" height={90} width={600} aria-hidden="true"
    onPointerDown={event => {
      const bounds = event.currentTarget.getBoundingClientRect();
      const position = ((event.clientX - bounds.left) / bounds.width * 600 - 12) / 576;
      select(Math.min(rows.length - 1, Math.max(0, Math.round(position * (rows.length - 1)))));
    }} />;
}

export function SignalPreview({ definition, nodeId }: { definition: object; nodeId: string }) {
  const [open, setOpen] = useState(false);
  const [datasets, setDatasets] = useState<Dataset[]>([]);
  const [datasetOffset, setDatasetOffset] = useState(0);
  const [datasetId, setDatasetId] = useState("");
  const [page, setPage] = useState<PreviewPage>();
  const [selected, setSelected] = useState(0);
  const [status, setStatus] = useState("");
  const [datasetStatus, setDatasetStatus] = useState("");
  const [busy, setBusy] = useState(false);
  const request = useRef(0);
  useEffect(() => {
    if (!open || !isTauri()) return;
    let active = true;
    void invoke<Dataset[]>("list_datasets", { offset: datasetOffset }).then(items => {
      if (!active) return;
      setDatasets(items);
      setDatasetId(current => items.some(item => item.id === current) ? current : items[0]?.id ?? "");
      setDatasetStatus(items.length ? "" : "No datasets on this page.");
    }, () => { if (active) setDatasetStatus("The dataset library is unavailable."); });
    return () => { active = false; };
  }, [open, datasetOffset]);
  useEffect(() => {
    request.current++;
    setPage(undefined);
    setSelected(0);
    setBusy(false);
    setStatus("");
    return () => { request.current++; };
  }, [datasetId, definition, nodeId]);

  async function load(offset: number) {
    setBusy(true);
    setStatus("Evaluating the preview…");
    const number = ++request.current;
    try {
      const next = await library<PreviewPage>({
        op: "preview_signal", dataset_id: datasetId, definition, node_id: nodeId, offset, count: pageSize,
      });
      if (request.current !== number) return;
      setPage(next);
      setSelected(0);
      setStatus(next.rows.length ? "" : "No observations in this preview.");
    } catch (error) {
      if (request.current === number) setStatus(libraryError(error, "Could not load the signal preview."));
    } finally {
      if (request.current === number) setBusy(false);
    }
  }

  const row = page?.rows[selected];
  return <details className="signal-preview" onToggle={event => setOpen(event.currentTarget.open)}>
    <summary>Signal preview</summary>
    <label>Preview dataset <select value={datasetId} onChange={event => setDatasetId(event.target.value)}>
      <option value="">Choose dataset</option>
      {datasets.map(dataset => <option key={dataset.id} value={dataset.id}>
        {dataset.instrument} · {dataset.rows.toLocaleString()} candles · {dataset.id.slice(0, 10)}
      </option>)}
    </select></label>
    {datasetOffset > 0 && <Button onClick={() => setDatasetOffset(offset => offset - 25)}>Previous datasets</Button>}
    {datasets.length === 25 && <Button onClick={() => setDatasetOffset(offset => offset + 25)}>More datasets</Button>}
    <Button disabled={!datasetId || busy} onClick={() => void load(0)}>Preview component</Button>
    {(datasetStatus || status) && <p role="status">{datasetStatus || status}</p>}
    {page && row && <>
      <p>{page.node} · {page.offset + 1}–{page.offset + page.rows.length} of {page.total} observations
        {page.truncated && " in the bounded preview"}</p>
      <Button disabled={busy || page.offset === 0} onClick={() => void load(Math.max(0, page.offset - pageSize))}>Previous observations</Button>
      <Button disabled={busy || page.offset + page.rows.length >= page.total} onClick={() => void load(page.offset + pageSize)}>Next observations</Button>
      <SignalTimeline rows={page.rows} selected={selected} select={setSelected} />
      <label>Preview observation <input type="range" min={0} max={page.rows.length - 1} value={selected}
        onChange={event => setSelected(Number(event.target.value))} aria-valuetext={time(row.available_ms)} /></label>
      <dl>
        <dt>Available at</dt><dd>{time(row.available_ms)}</dd>
        <dt>Candle open</dt><dd>{time(row.open_ms)}</dd>
        <dt>Output</dt><dd>{display(row.value)}</dd>
        {row.state === "late" && <><dt>Availability</dt><dd>Late observation</dd></>}
        {row.state === "unavailable" && <><dt>Availability</dt><dd>Warm-up or missing input</dd></>}
        {Object.entries(row.inputs).map(([port, value]) => <div key={port}>
          <dt>Input · {port}</dt><dd>{display(value)}</dd>
        </div>)}
      </dl>
    </>}
  </details>;
}
