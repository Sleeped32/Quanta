import { invoke, isTauri } from "@tauri-apps/api/core";
import { Button } from "@quanta/desktop/ui";
import { useEffect, useId, useRef, useState } from "react";
import { VersionPicker, type Version } from "../research/StrategyVersions";
import { readUtc } from "./utc";
import { ReplayCandles } from "./ReplayCandles";
import { ReplaySessions, type SavedReplay } from "./ReplaySessions";
import "../research/decisionInspector.css";
import "./historicalReplay.css";

type Dataset = { id: string; instrument: string; rows: number };
export type Candle = {
  openTimeMs: number; closeTimeMs: number; open: string; high: string; low: string; close: string; volume: string;
};
type Event = { kind: "open"; atMs: number; price: string } | { kind: "close"; atMs: number; candle: Candle };
type OrderSide = "buy" | "sell";
type ReplayOrder = {
  id: number; intent: { side: OrderSide; quantity: string | null }; submitted_ms: number; resolved_ms: number | null;
  status: "pending" | "filled" | "rejected" | "cancelled"; reason: string | null;
};
type ReplayFill = {
  order_id: number; at_ms: number; price: string; quantity: string;
  reference: string; gross: string; fee: string; realized: string;
};
type ReplayAccount = {
  cash: string; quantity: string; realized: string; equity: string; baseAsset: string; quoteAsset: string;
  orderCount: number; costBasis: string; marketValue: string; unrealized: string;
  orders: ReplayOrder[];
  fills: ReplayFill[];
};
type Breakpoint = { kind: "event"; position: number } | { kind: "open" | "close" | "signal" };
type PauseMode = Breakpoint["kind"] | "none";
type Snapshot = {
  generation: number; datasetId: string; instrument: string; venue: string; timeframeMs: number;
  complete: boolean; position: number; event: Event | null; more: boolean; clockMs: number | null; playing: boolean;
  revision: number; recent: Observed[]; account: ReplayAccount; breakpointHit: Breakpoint | null;
  strategy: { id: string; name: string } | null;
  decision: { position: number; atMs: number; action: OrderSide | "hold"; reason: string } | null;
};
type Observed = { position: number; event: Event };
const orderReasons: Record<string, string> = {
  missed_eligible_open: "The scheduled open preceded the close release",
  missing_open: "The next scheduled open was missing",
  end_of_data: "Replay window ended before the next open",
  insufficient_balance_or_size: "Insufficient balance or quantity below the market lot size",
};
const decisionReasons: Record<string, string> = {
  hold: "No signal", warmup: "Warming up", pending_order: "Order pending",
  late_observation: "Delayed close", below_base_atom: "Size below the minimum unit",
};
const utc = new Intl.DateTimeFormat(undefined, { dateStyle: "short", timeStyle: "medium", timeZone: "UTC" });

export function HistoricalReplay() {
  const [datasets, setDatasets] = useState<Dataset[]>([]);
  const [offset, setOffset] = useState(0);
  const [id, setId] = useState("");
  const [start, setStart] = useState("");
  const [mode, setMode] = useState("manual");
  const [version, setVersion] = useState<Version>();
  const [replay, setReplay] = useState<Snapshot>();
  const [rate, setRate] = useState(1);
  const [pauseOn, setPauseOn] = useState<PauseMode>("none");
  const [breakpointEvent, setBreakpointEvent] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [signalExhausted, setSignalExhausted] = useState(false);
  const playingGeneration = useRef<number | undefined>(undefined);
  const startMs = start.trim() === "" ? 0 : readUtc(start);
  const generation = replay?.generation;
  const playing = replay?.playing ?? false;

  const eventNumber = Number(breakpointEvent);
  const invalidBreakpoint = pauseOn === "event" && (
    !Number.isSafeInteger(eventNumber) || eventNumber <= (replay?.position ?? 0) || eventNumber > 20_000
  );
  const breakpoint: Breakpoint | null = pauseOn === "none" ? null
    : pauseOn === "event" ? { kind: "event", position: eventNumber } : { kind: pauseOn };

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

  const strategyRevision = mode === "published" ? version?.id : mode === "buy-hold" ? mode : null;

  async function begin() {
    setBusy(true);
    setSignalExhausted(false);
    setError("");
    try {
      setReplay(await invoke<Snapshot>("start_historical_replay", { datasetId: id, startMs, strategyRevision }));
      setPauseOn("none");
      setBreakpointEvent("");
    } catch (reason) {
      setError(typeof reason === "string" ? reason : "Could not start historical replay.");
    } finally {
      setBusy(false);
    }
  }

  async function saveSession(name: string) {
    if (!replay) return;
    setBusy(true);
    setError("");
    try {
      return await invoke<SavedReplay>("save_historical_replay_session", { generation: replay.generation, name });
    } catch (reason) {
      setError(typeof reason === "string" ? reason : "Could not save the replay session.");
    } finally {
      setBusy(false);
    }
  }

  async function openSession(sessionId: number) {
    setBusy(true);
    setError("");
    try {
      const restored = await invoke<Snapshot>("open_historical_replay_session", { id: sessionId });
      setReplay(restored);
      setPauseOn("none");
      setBreakpointEvent("");
      setSignalExhausted(false);
      return true;
    } catch (reason) {
      setError(typeof reason === "string" ? reason : "Could not open the saved replay session.");
      return false;
    } finally {
      setBusy(false);
    }
  }

  async function control(action: "step" | "signal" | "restart" | "play" | "pause") {
    if (!replay) return;
    setBusy(true);
    setError("");
    setSignalExhausted(false);
    try {
      const generation = replay.generation;
      let next: Snapshot;
      if (action === "signal") {
        next = await invoke<Snapshot>("step_historical_replay_signal", { generation });
        const decision = next.decision;
        setSignalExhausted(next.complete && !(decision?.position === next.position && decision.action !== "hold"));
      } else if (action === "play") {
        next = await invoke<Snapshot>("play_historical_replay", { generation, rate, breakpoint });
      } else if (action === "pause") {
        next = await invoke<Snapshot>("pause_historical_replay", { generation });
      } else {
        next = await invoke<Snapshot>("step_historical_replay", { generation, restart: action === "restart" });
      }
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
    <div>
      <label>Trading <select value={mode} disabled={busy || playing}
        onChange={event => setMode(event.currentTarget.value)}>
        <option value="manual">Manual</option>
        <option value="buy-hold">Buy and hold</option>
        <option value="published">Published structured strategy</option>
      </select></label>
      {mode === "published" && <VersionPicker kind="structured" selected={version} onSelect={setVersion} />}
    </div>
    <Button disabled={playing || !id || strategyRevision === undefined || !Number.isSafeInteger(startMs) || startMs < 0} busy={busy}
      onClick={() => void begin()}>Start replay</Button>
    <ReplaySessions disabled={busy || playing} canSave={replay !== undefined} save={saveSession} open={openSession} />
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
      <div>
        <label>Pause on <select value={pauseOn} disabled={busy || playing || replay.complete}
          onChange={event => setPauseOn(event.currentTarget.value as PauseMode)}>
          <option value="none">Off</option>
          <option value="event">Event number</option>
          <option value="open">Next open</option>
          <option value="close">Next available close</option>
          {replay.strategy && <option value="signal">Next strategy signal</option>}
        </select></label>
        {pauseOn === "event" && <label>Event number <input type="number" min={replay.position + 1} max={20_000}
          value={breakpointEvent} disabled={busy || playing || replay.complete}
          onChange={event => setBreakpointEvent(event.currentTarget.value)} /></label>}
      </div>
      <Button disabled={busy || replay.complete || (!playing && invalidBreakpoint)}
        onClick={() => void control(playing ? "pause" : "play")}>{playing ? "Pause" : "Play"}</Button>
      <Button disabled={busy || playing || replay.complete}
        onClick={() => void control("step")}>Next event</Button>
      {replay.strategy && <Button disabled={busy || playing || replay.complete}
        onClick={() => void control("signal")}>Next signal</Button>}
      <Button disabled={busy || replay.position === 0} onClick={() => void control("restart")}>Restart window</Button>
      {replay.breakpointHit && <p role="status">Paused at event {replay.position}
        {replay.breakpointHit.kind === "open" && " · Market open"}
        {replay.breakpointHit.kind === "close" && " · Available close"}
        {replay.breakpointHit.kind === "signal" && " · Strategy signal"}</p>}
      {signalExhausted && <p role="status">No further signals in this replay window.</p>}
      {replay.complete && <p>{replay.more
        ? "Window complete. Start a later window to continue through this dataset." : "Replay complete."}</p>}
      {replay.strategy
        ? <fieldset>
          <legend>Strategy account · {replay.strategy.name}
            {replay.strategy.id !== "buy-hold" && ` · ${replay.strategy.id.slice(0, 12)}`}</legend>
          <PositionInspector account={replay.account} event={replay.event} />
          <p>{replay.decision ? <>
            Event {replay.decision.position} · {utc.format(replay.decision.atMs)} UTC · {" "}
            {replay.decision.action === "hold" ? (decisionReasons[replay.decision.reason] ?? "Hold")
              : replay.decision.action === "buy" ? "Buy signal" : "Sell signal"}
          </> : "Waiting for an available close."}</p>
          <OrderLedger key={`${replay.generation}:${replay.position > 0}`} account={replay.account} />
        </fieldset>
        : <ManualTrading key={replay.generation} replay={replay} busy={busy} submit={submitOrder} />}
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
  const { baseAsset, orders } = replay.account;
  const pending = orders[orders.length - 1]?.status === "pending";
  const available = replay.position > 0 && !replay.playing && !replay.complete && !pending;
  const validSize = /^[0-9]{1,16}(\.[0-9]{1,8})?$/.test(quantity) && /[1-9]/.test(quantity);

  return <fieldset>
    <legend>Simulated spot orders</legend>
    <PositionInspector account={replay.account} event={replay.event} />
    <p>{pending ? "Order pending until the next observed open." : replay.complete
      ? "This replay window is complete."
      : "Pause after observing a market event to place a market order. Orders settle at the next observed open."}</p>
    <label>Quantity ({baseAsset}) <input value={quantity} inputMode="decimal" maxLength={25}
      disabled={!available || busy} onChange={event => setQuantity(event.currentTarget.value)} /></label>
    <Button disabled={!available || !validSize || busy} onClick={() => void submit("buy", quantity)}>Buy</Button>
    <Button disabled={!available || !validSize || busy} onClick={() => void submit("sell", quantity)}>Sell</Button>
    <OrderLedger key={`${replay.generation}:${replay.position > 0}`} account={replay.account} />
  </fieldset>;
}

function PositionInspector({ account, event }: { account: ReplayAccount; event: Event | null }) {
  const { cash, quantity, baseAsset, quoteAsset, equity, realized, costBasis, marketValue, unrealized } = account;
  const mark = event?.kind === "open" ? event.price : event?.candle.close;
  return <>
    <p>Cash {cash} {quoteAsset} · Position {quantity} {baseAsset} · Equity {equity} {quoteAsset}
      {" · "}Realized P&L {realized} {quoteAsset}</p>
    <details>
      <summary>Position details</summary>
      <dl className="replay-inspector-details">
        <dt>Observed mark</dt>
        <dd>{event && mark
          ? `${mark} ${quoteAsset} · ${event.kind} · ${utc.format(event.atMs)} UTC`
          : "Waiting for a market event"}</dd>
        <dt>Remaining cost basis</dt><dd>{costBasis} {quoteAsset}</dd>
        <dt>Market value</dt><dd>{marketValue} {quoteAsset}</dd>
        <dt>Unrealized P&L</dt><dd>{unrealized} {quoteAsset}</dd>
      </dl>
    </details>
  </>;
}

function OrderLedger({ account }: { account: ReplayAccount }) {
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const inspectorId = useId();
  const { orders, fills, baseAsset, quoteAsset, orderCount } = account;
  if (orders.length === 0) return null;
  const fillsByOrder = new Map(fills.map(fill => [fill.order_id, fill]));
  const selected = orders.find(order => order.id === selectedId);
  return <>
    <div className="decision-inspector__table" style={{ maxBlockSize: "12rem" }}>
      <table aria-label="Simulated orders">
        {orderCount > orders.length && <caption>Showing the latest {orders.length} of {orderCount} orders</caption>}
        <thead><tr><th scope="col">Order</th><th scope="col">Submitted (UTC)</th>
          <th scope="col">Status</th><th scope="col">Settlement (UTC)</th><th scope="col">Details</th></tr></thead>
        <tbody>{[...orders].reverse().map(order => {
          const fill = fillsByOrder.get(order.id);
          const expanded = selectedId === order.id;
          return <tr key={order.id}>
            <th scope="row">#{order.id} · {order.intent.side}{" "}
              {order.intent.quantity === null ? "· available balance" : `${order.intent.quantity} ${baseAsset}`}</th>
            <td>{utc.format(order.submitted_ms)}</td>
            <td>{order.status}{order.reason && ` · ${orderReasons[order.reason] ?? order.reason}`}</td>
            <td>{order.resolved_ms === null ? "—" : utc.format(order.resolved_ms)}
              {fill && ` · ${fill.quantity} ${baseAsset} at ${fill.price} ${quoteAsset}`}</td>
            <td><Button aria-label={`${expanded ? "Hide" : "Inspect"} order #${order.id}`}
              aria-expanded={expanded} aria-controls={inspectorId}
              onClick={() => setSelectedId(expanded ? null : order.id)}>
              {expanded ? "Hide" : "Inspect"}
            </Button></td>
          </tr>;
        })}</tbody>
      </table>
    </div>
    <div id={inspectorId}>
      {selected && <OrderDetails order={selected} fill={fillsByOrder.get(selected.id)}
        baseAsset={baseAsset} quoteAsset={quoteAsset} />}
    </div>
  </>;
}

function OrderDetails({ order, fill, baseAsset, quoteAsset }: {
  order: ReplayOrder; fill?: ReplayFill; baseAsset: string; quoteAsset: string;
}) {
  return <section aria-label={`Order #${order.id} details`}>
    <h3>Order #{order.id} · {order.intent.side}</h3>
    <dl className="replay-inspector-details">
      <dt>Requested size</dt>
      <dd>{order.intent.quantity === null ? "Available balance" : `${order.intent.quantity} ${baseAsset}`}</dd>
      <dt>Submitted</dt><dd>{utc.format(order.submitted_ms)} UTC</dd>
      <dt>Status</dt><dd>{order.status}{order.reason && ` · ${orderReasons[order.reason] ?? order.reason}`}</dd>
      {order.resolved_ms !== null && <><dt>Resolved</dt><dd>{utc.format(order.resolved_ms)} UTC</dd></>}
      {fill && <>
        <dt>Filled</dt><dd>{fill.quantity} {baseAsset} at {fill.price} {quoteAsset} · {utc.format(fill.at_ms)} UTC</dd>
        <dt>Reference price</dt><dd>{fill.reference} {quoteAsset}</dd>
        <dt>Gross value</dt><dd>{fill.gross} {quoteAsset}</dd>
        <dt>Fee</dt><dd>{fill.fee} {quoteAsset}</dd>
        <dt>Realized P&L</dt><dd>{fill.realized} {quoteAsset}</dd>
      </>}
    </dl>
  </section>;
}

function acceptSnapshot(current: Snapshot | undefined, next: Snapshot): Snapshot | undefined {
  return current?.generation === next.generation && current.revision <= next.revision ? next : current;
}
