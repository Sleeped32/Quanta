import { invoke, isTauri } from "@tauri-apps/api/core";
import { Button } from "@quanta/desktop/ui";
import { useEffect, useRef, useState } from "react";
import { readUtc } from "./utc";
import { ReplayCandles } from "./ReplayCandles";
import "../research/decisionInspector.css";

type Dataset = { id: string; instrument: string; rows: number };
export type Candle = {
  openTimeMs: number; closeTimeMs: number; open: string; high: string; low: string; close: string; volume: string;
};
type Event = { kind: "open"; atMs: number; price: string } | { kind: "close"; atMs: number; candle: Candle };
type OrderSide = "buy" | "sell";
type ManualAccount = {
  cash: string; quantity: string; realized: string; equity: string; baseAsset: string; quoteAsset: string;
  orders: {
    id: number; intent: { side: OrderSide; quantity: string }; submitted_ms: number; resolved_ms: number | null;
    status: "pending" | "filled" | "rejected" | "cancelled"; reason: string | null;
  }[];
  fills: { order_id: number; price: string; quantity: string }[];
};
type Snapshot = {
  generation: number; datasetId: string; instrument: string; venue: string; timeframeMs: number;
  complete: boolean; position: number; more: boolean; clockMs: number | null; playing: boolean;
  revision: number; recent: Observed[]; account: ManualAccount;
};
type Observed = { position: number; event: Event };
const orderReasons: Record<string, string> = {
  end_of_data: "Replay window ended before the next open",
  insufficient_balance_or_size: "Insufficient balance or quantity below the market lot size",
};
const utc = new Intl.DateTimeFormat(undefined, { dateStyle: "short", timeStyle: "medium", timeZone: "UTC" });

export function HistoricalReplay() {
  const [datasets, setDatasets] = useState<Dataset[]>([]);
  const [offset, setOffset] = useState(0);
  const [id, setId] = useState("");
  const [start, setStart] = useState("");
  const [replay, setReplay] = useState<Snapshot>();
  const [rate, setRate] = useState(1);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const playingGeneration = useRef<number | undefined>(undefined);
  const startMs = start.trim() === "" ? 0 : readUtc(start);
  const generation = replay?.generation;
  const playing = replay?.playing ?? false;

  useEffect(() => {
    if (!isTauri()) return;
    let active = true;
    void invoke<Dataset[]>("list_datasets", { offset }).then(
      rows => { if (active) { setDatasets(rows); setId(rows[0]?.id ?? ""); } },
      () => { if (active) setError("Could not read pinned datasets."); },
    );
    return () => { active = false; };
  }, [offset]);

  useEffect(() => {
    playingGeneration.current = playing ? generation : undefined;
    if (!playing || generation === undefined) return;
    let active = true;
    let timer: ReturnType<typeof setTimeout>;
    async function tick() {
      try {
        const next = await invoke<Snapshot>("tick_historical_replay", { generation });
        if (!active) return;
        setReplay(current => acceptSnapshot(current, next));
        if (next.playing) timer = setTimeout(() => void tick(), 100);
      } catch {
        if (active) setError("Could not update replay playback.");
      }
    }
    timer = setTimeout(() => void tick(), 100);
    return () => { active = false; clearTimeout(timer); };
  }, [generation, playing]);

  useEffect(() => () => {
    const generation = playingGeneration.current;
    if (generation !== undefined) void invoke("pause_historical_replay", { generation }).catch(() => {});
  }, []);

  async function begin() {
    setBusy(true);
    setError("");
    try {
      setReplay(await invoke<Snapshot>("start_historical_replay", { datasetId: id, startMs }));
    } catch (reason) {
      setError(typeof reason === "string" ? reason : "Could not start historical replay.");
    } finally {
      setBusy(false);
    }
  }

  async function control(action: "step" | "restart" | "play" | "pause") {
    if (!replay) return;
    setBusy(true);
    setError("");
    try {
      const generation = replay.generation;
      const next = action === "play"
        ? await invoke<Snapshot>("play_historical_replay", { generation, rate })
        : action === "pause"
          ? await invoke<Snapshot>("pause_historical_replay", { generation })
          : await invoke<Snapshot>("step_historical_replay", { generation, restart: action === "restart" });
      setReplay(current => acceptSnapshot(current, next));
    } catch (reason) {
      setError(typeof reason === "string" ? reason : "Could not control historical replay.");
    } finally {
      setBusy(false);
    }
  }

  async function submitOrder(side: OrderSide, quantity: string) {
    if (!replay) return;
    setBusy(true);
    setError("");
    try {
      const next = await invoke<Snapshot>("submit_historical_replay_order", {
        generation: replay.generation, revision: replay.revision, side, quantity,
      });
      setReplay(current => acceptSnapshot(current, next));
    } catch (reason) {
      setError(typeof reason === "string" ? reason : "Could not submit the simulated order.");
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
    <Button disabled={playing || !id || !Number.isSafeInteger(startMs) || startMs < 0} busy={busy}
      onClick={() => void begin()}>Start replay</Button>
    {error && <p role="status">{error}</p>}
    {replay && <>
      <p role="status">{replay.instrument} · {replay.venue} · {replay.timeframeMs / 1000}s candles
        {" · "}{replay.position} observed {replay.position === 1 ? "event" : "events"}
        {replay.clockMs !== null && ` · ${utc.format(replay.clockMs)} UTC`}</p>
      <label>Playback speed <select value={rate} disabled={busy || playing}
        onChange={event => setRate(Number(event.currentTarget.value))}>
        {[1, 2, 4, 8].map(speed => <option key={speed} value={speed}>
          {speed} {speed === 1 ? "candle interval" : "candle intervals"}/s
        </option>)}
      </select></label>
      <Button disabled={busy || replay.complete}
        onClick={() => void control(playing ? "pause" : "play")}>{playing ? "Pause" : "Play"}</Button>
      <Button disabled={busy || playing || replay.complete}
        onClick={() => void control("step")}>Next event</Button>
      <Button disabled={busy || replay.position === 0} onClick={() => void control("restart")}>Restart window</Button>
      {replay.complete && <p>{replay.more
        ? "Window complete. Start a later window to continue through this dataset." : "Replay complete."}</p>}
      <ManualTrading key={replay.generation} replay={replay} busy={busy} submit={submitOrder} />
      <ReplayCandles generation={replay.generation} position={replay.position} />
      {replay.recent.length > 0 && <div className="decision-inspector__table">
        <table aria-label="Observed replay events">
          <thead><tr><th scope="col">Event</th><th scope="col">Available (UTC)</th><th scope="col">Market data</th></tr></thead>
          <tbody>{replay.recent.map(({ position, event }) => <tr key={position}>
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

function ManualTrading({ replay, busy, submit }: {
  replay: Snapshot; busy: boolean; submit: (side: OrderSide, quantity: string) => Promise<void>;
}) {
  const [quantity, setQuantity] = useState("1");
  const { cash, quantity: position, realized, equity, baseAsset, quoteAsset, orders, fills } = replay.account;
  const pending = orders[orders.length - 1]?.status === "pending";
  const available = replay.position > 0 && !replay.playing && !replay.complete && !pending;
  const validSize = /^[0-9]{1,16}(\.[0-9]{1,8})?$/.test(quantity) && /[1-9]/.test(quantity);
  const fillsByOrder = new Map(fills.map(fill => [fill.order_id, fill]));

  return <fieldset>
    <legend>Simulated spot orders</legend>
    <p>Cash {cash} {quoteAsset} · Position {position} {baseAsset} · Equity {equity} {quoteAsset}
      {" · "}Realized P&L {realized} {quoteAsset}</p>
    <p>{pending ? "Order pending until the next observed open." : replay.complete
      ? "This replay window is complete."
      : "Pause after observing a market event to place a market order. Orders settle at the next observed open."}</p>
    <label>Quantity ({baseAsset}) <input value={quantity} inputMode="decimal" maxLength={25}
      disabled={!available || busy} onChange={event => setQuantity(event.currentTarget.value)} /></label>
    <Button disabled={!available || !validSize || busy} onClick={() => void submit("buy", quantity)}>Buy</Button>
    <Button disabled={!available || !validSize || busy} onClick={() => void submit("sell", quantity)}>Sell</Button>
    {orders.length > 0 && <div className="decision-inspector__table" style={{ maxBlockSize: "12rem" }}>
      <table aria-label="Simulated orders">
        <thead><tr><th scope="col">Order</th><th scope="col">Submitted (UTC)</th>
          <th scope="col">Status</th><th scope="col">Settlement (UTC)</th></tr></thead>
        <tbody>{[...orders].reverse().map(order => {
          const fill = fillsByOrder.get(order.id);
          return <tr key={order.id}>
            <th scope="row">#{order.id} · {order.intent.side} {order.intent.quantity} {baseAsset}</th>
            <td>{utc.format(order.submitted_ms)}</td>
            <td>{order.status}{order.reason && ` · ${orderReasons[order.reason] ?? order.reason}`}</td>
            <td>{order.resolved_ms === null ? "—" : utc.format(order.resolved_ms)}
              {fill && ` · ${fill.quantity} ${baseAsset} at ${fill.price} ${quoteAsset}`}</td>
          </tr>;
        })}</tbody>
      </table>
    </div>}
  </fieldset>;
}

function acceptSnapshot(current: Snapshot | undefined, next: Snapshot): Snapshot | undefined {
  return current?.generation === next.generation && current.revision <= next.revision ? next : current;
}
