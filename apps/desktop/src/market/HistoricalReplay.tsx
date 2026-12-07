import { invoke, isTauri } from "@tauri-apps/api/core";
import { Button } from "@quanta/desktop/ui";
import { useEffect, useState } from "react";
import { readUtc } from "./utc";
import "../research/decisionInspector.css";

type Dataset = { id: string; instrument: string; rows: number };
type Candle = {
  openTimeMs: number; closeTimeMs: number; open: string; high: string; low: string; close: string; volume: string;
};
type Event = { kind: "open"; atMs: number; price: string } | { kind: "close"; atMs: number; candle: Candle };
type Snapshot = {
  generation: number; datasetId: string; instrument: string; venue: string; timeframeMs: number;
  total: number; position: number; more: boolean; event: Event | null;
};
type Observed = { position: number; event: Event };
const utc = new Intl.DateTimeFormat(undefined, { dateStyle: "short", timeStyle: "medium", timeZone: "UTC" });

export function HistoricalReplay() {
  const [datasets, setDatasets] = useState<Dataset[]>([]);
  const [offset, setOffset] = useState(0);
  const [id, setId] = useState("");
  const [start, setStart] = useState("");
  const [replay, setReplay] = useState<Snapshot>();
  const [observed, setObserved] = useState<Observed[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const startMs = start.trim() === "" ? 0 : readUtc(start);

  useEffect(() => {
    if (!isTauri()) return;
    let active = true;
    void invoke<Dataset[]>("list_datasets", { offset }).then(
      rows => { if (active) { setDatasets(rows); setId(rows[0]?.id ?? ""); } },
      () => { if (active) setError("Could not read pinned datasets."); },
    );
    return () => { active = false; };
  }, [offset]);

  async function begin() {
    setBusy(true);
    setError("");
    try {
      setReplay(await invoke<Snapshot>("start_historical_replay", { datasetId: id, startMs }));
      setObserved([]);
    } catch (reason) {
      setError(typeof reason === "string" ? reason : "Could not start historical replay.");
    } finally {
      setBusy(false);
    }
  }

  async function step(restart: boolean) {
    if (!replay) return;
    setBusy(true);
    setError("");
    try {
      const next = await invoke<Snapshot>("step_historical_replay", { generation: replay.generation, restart });
      setReplay(next);
      const event = next.event;
      if (restart) setObserved([]);
      else if (event && next.position > replay.position) {
        setObserved(previous => [...previous.slice(-15), { position: next.position, event }]);
      }
    } catch (reason) {
      setError(typeof reason === "string" ? reason : "Could not step historical replay.");
    } finally {
      setBusy(false);
    }
  }

  return <section aria-label="Historical replay controls">
    <label>Dataset <select value={id} disabled={busy} onChange={event => setId(event.currentTarget.value)}>
      {datasets.map(dataset => <option key={dataset.id} value={dataset.id}>
        {dataset.instrument} · {dataset.rows} candles · {dataset.id.slice(0, 10)}
      </option>)}
    </select></label>
    {offset > 0 && <Button disabled={busy} onClick={() => setOffset(current => current - 25)}>Previous datasets</Button>}
    {datasets.length === 25 && <Button disabled={busy} onClick={() => setOffset(current => current + 25)}>More datasets</Button>}
    <label>Start (UTC) <input value={start} placeholder="First candle" maxLength={19}
      disabled={busy} onChange={event => setStart(event.currentTarget.value)} /></label>
    <Button disabled={!id || !Number.isSafeInteger(startMs) || startMs < 0} busy={busy}
      onClick={() => void begin()}>Start replay</Button>
    {error && <p role="status">{error}</p>}
    {replay && <>
      <p role="status">{replay.instrument} · {replay.venue} · {replay.timeframeMs / 1000}s candles
        {" · "}{replay.position} of {replay.total} events
        {replay.event && ` · ${utc.format(replay.event.atMs)} UTC`}</p>
      <Button disabled={busy || replay.position === replay.total} onClick={() => void step(false)}>Next event</Button>
      <Button disabled={busy || replay.position === 0} onClick={() => void step(true)}>Restart window</Button>
      {replay.position === replay.total && <p>{replay.more
        ? "Window complete. Start a later window to continue through this dataset." : "Replay complete."}</p>}
      {observed.length > 0 && <div className="decision-inspector__table">
        <table aria-label="Observed replay events">
          <thead><tr><th scope="col">Event</th><th scope="col">Available (UTC)</th><th scope="col">Market data</th></tr></thead>
          <tbody>{observed.map(({ position, event }) => <tr key={position}>
            <th scope="row">{position} · {event.kind === "open" ? "Open" : "Close"}</th>
            <td>{utc.format(event.atMs)}</td>
            <td>{event.kind === "open" ? event.price : <>
              <div>Candle opened {utc.format(event.candle.openTimeMs)}</div>
              <div>Open {event.candle.open} · High {event.candle.high} · Low {event.candle.low} · Close {event.candle.close}</div>
              <div>Volume {event.candle.volume}</div>
            </>}</td>
          </tr>)}</tbody>
        </table>
      </div>}
    </>}
  </section>;
}
