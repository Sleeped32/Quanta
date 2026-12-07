import { invoke } from "@tauri-apps/api/core";
import { useEffect, useRef, useState } from "react";
import {
  CandlestickSeries, ColorType, HistogramSeries, LineSeries, createChart,
  createSeriesMarkers, version as lightweightVersion, type UTCTimestamp,
} from "lightweight-charts";
import { init, use, version as echartsVersion } from "echarts/core";
import { LineChart } from "echarts/charts";
import { GridComponent, TooltipComponent } from "echarts/components";
import { CanvasRenderer } from "echarts/renderers";
import {
  fixtureSizes, makeFixture, readWindow, stepSeconds, windowLimit,
  type ChartFixture, type FixtureSize,
} from "./chartFixture";
import "./chartLab.css";

use([LineChart, GridComponent, TooltipComponent, CanvasRenderer]);

type SyntheticRow = ReturnType<typeof readWindow>[number];
type Row = Omit<SyntheticRow, "ema"> & { ema?: number };
interface HistoricalWindow {
  id: string;
  count: number;
  start: number;
  end: number;
  rows: Row[];
}
const utc = (seconds: number) => new Date(seconds * 1000).toISOString().slice(0, 16).replace("T", " ");
const colors = { surface: "#232933", grid: "#3b4252", text: "#d8dee9", cyan: "#88c0d0" };
const countFormat = new Intl.NumberFormat("en-GB");
const resultKey = "quanta-lab.chart-validation";
const frame = () => new Promise<number>((resolve) => requestAnimationFrame(resolve));

function createViews(priceHost: HTMLElement, analyticsHost: HTMLElement, onCursor: (row: Row | null) => void) {
  const price = createChart(priceHost, {
    localization: { locale: "en-GB" },
    layout: { background: { type: ColorType.Solid, color: colors.surface }, textColor: colors.text },
    grid: { vertLines: { color: colors.grid }, horzLines: { color: colors.grid } },
    timeScale: { timeVisible: true },
  });
  const candles = price.addSeries(CandlestickSeries, {
    upColor: "#a3be8c", downColor: "#bf616a", borderVisible: false,
    wickUpColor: "#a3be8c", wickDownColor: "#bf616a",
  });
  const overlay = price.addSeries(LineSeries, { color: colors.cyan, lineWidth: 1, priceLineVisible: false });
  const volume = price.addSeries(HistogramSeries, { color: "#81a1c1", priceFormat: { type: "volume" } }, 1);
  price.panes()[1].setStretchFactor(0.28);
  const markers = createSeriesMarkers(candles);
  const analytics = init(analyticsHost, undefined, { renderer: "canvas" });

  let rows: Row[] = [];
  const rowAt = (seconds: number) => {
    if (!Number.isFinite(seconds) || !rows.length) return undefined;
    return rows[Math.round((seconds - rows[0].time) / stepSeconds)];
  };

  const marketCursor = (row: Row) => {
    price.setCrosshairPosition(row.close, row.time as UTCTimestamp, candles);
  };
  const analyticsCursor = (row: Row) => {
    const x = analytics.convertToPixel({ xAxisIndex: 0 }, row.time * 1000);
    if (typeof x === "number" && Number.isFinite(x)) {
      analytics.dispatchAction({ type: "updateAxisPointer", currTrigger: "mousemove", x, y: 40 });
    }
  };
  price.subscribeCrosshairMove(({ time }) => {
    const row = typeof time === "number" ? rowAt(time) : undefined;
    if (row) analyticsCursor(row);
    else analytics.dispatchAction({ type: "updateAxisPointer", currTrigger: "leave" });
    onCursor(row ?? null);
  });
  analytics.getZr().on("mousemove", (event) => {
    if (!rows.length) return;
    const milliseconds = analytics.convertFromPixel({ xAxisIndex: 0 }, event.offsetX);
    const row = typeof milliseconds === "number" ? rowAt(milliseconds / 1000) : undefined;
    if (row) marketCursor(row);
    else price.clearCrosshairPosition();
    onCursor(row ?? null);
  });
  analytics.getZr().on("globalout", () => {
    price.clearCrosshairPosition();
    onCursor(null);
  });

  const observer = new ResizeObserver(() => {
    if (priceHost.clientWidth && priceHost.clientHeight) {
      price.resize(priceHost.clientWidth, priceHost.clientHeight);
    }
    if (analyticsHost.clientWidth && analyticsHost.clientHeight) analytics.resize();
  });
  observer.observe(priceHost);
  observer.observe(analyticsHost);

  return {
    draw(next: Row[], synthetic = true) {
      rows = next;
      const start = performance.now();
      candles.setData(rows.map(({ time, open, high, low, close }) => ({
        time: time as UTCTimestamp, open, high, low, close,
      })));
      overlay.setData(rows.flatMap(({ time, ema }) => ema === undefined ? [] : [{ time: time as UTCTimestamp, value: ema }]));
      volume.setData(rows.map(({ time, volume }) => ({ time: time as UTCTimestamp, value: volume })));
      markers.setMarkers(synthetic ? rows.filter((_, index) => index % 100 === 25).map(({ time }) => ({
        time: time as UTCTimestamp, position: "aboveBar", shape: "circle", color: "#ebcb8b",
      })) : []);
      candles.priceScale().setAutoScale(true);
      volume.priceScale().setAutoScale(true);
      price.timeScale().fitContent();
      const priceMs = performance.now() - start;
      const analyticsStart = performance.now();
      analytics.setOption({
        useUTC: true,
        animation: false,
        textStyle: { color: colors.text },
        backgroundColor: colors.surface,
        grid: { left: 56, right: 20, top: 25, bottom: 34 },
        xAxis: {
          type: "time", min: rows[0].time * 1000, max: rows[rows.length - 1].time * 1000,
          axisPointer: { label: { show: false } },
        },
        yAxis: { type: "value", axisLabel: { formatter: "{value}%" }, splitLine: { lineStyle: { color: colors.grid } } },
        tooltip: { trigger: "axis", axisPointer: { type: "line" } },
        series: [{
          type: "line", showSymbol: false, lineStyle: { color: colors.cyan, width: 1 },
          data: rows.map(({ time, drawdown }) => [time * 1000, drawdown]),
        }],
      });
      return { priceMs, analyticsMs: performance.now() - analyticsStart };
    },
    position(index: number) {
      const row = rows[index];
      marketCursor(row);
      analyticsCursor(row);
    },
    dispose() {
      observer.disconnect();
      analytics.dispose();
      price.remove();
    },
  };
}

interface Measurement {
  input: FixtureSize;
  rendered: number;
  bytes: number;
  fingerprint: string;
  generateMs: number;
  priceMs: number;
  analyticsMs: number;
  readyMs: number;
  frameMedianMs: number;
  frameP95Ms: number;
}

const percentile = (values: number[], fraction: number) => {
  const sorted = [...values].sort((first, second) => first - second);
  return sorted[Math.ceil(sorted.length * fraction) - 1];
};

export default function ChartLab() {
  const priceHost = useRef<HTMLDivElement>(null);
  const analyticsHost = useRef<HTMLDivElement>(null);
  const views = useRef<ReturnType<typeof createViews> | null>(null);
  const fixture = useRef<ChartFixture | null>(null);
  const task = useRef<AbortController | null>(null);
  const [end, setEnd] = useState(0);
  const [historical, setHistorical] = useState<HistoricalWindow | null>(null);
  const [size, setSize] = useState<FixtureSize>(10_000);
  const [busy, setBusy] = useState(false);
  const [progress, setProgress] = useState("");
  const [error, setError] = useState("");
  const [cursor, setCursor] = useState<Row | null>(null);
  const [measurements, setMeasurements] = useState<Measurement[]>([]);

  function showWindow(source: ChartFixture, until: number) {
    const chartViews = views.current;
    if (!chartViews) throw new Error("Charts are unavailable.");
    const rows = readWindow(source, until);
    setEnd(until);
    setCursor(null);
    return { rendered: rows.length, ...chartViews.draw(rows) };
  }

  async function run(count: FixtureSize, benchmark: boolean) {
    task.current?.abort();
    const controller = new AbortController();
    task.current = controller;
    setBusy(true);
    setError("");
    if (benchmark) setMeasurements([]);
    const results: Measurement[] = [];

    try {
      for (const input of benchmark ? fixtureSizes : [count]) {
        setProgress(`Generating ${countFormat.format(input)} observations…`);
        const start = performance.now();
        fixture.current = null;
        const source = await makeFixture(input, controller.signal);
        const generateMs = performance.now() - start;
        controller.signal.throwIfAborted();
        fixture.current = source;
        setHistorical(null);
        setSize(input);
        const drawStart = performance.now();
        const draw = showWindow(source, source.count);
        if (!benchmark) continue;
        await frame();
        let previous = await frame();
        const readyMs = performance.now() - drawStart;
        const intervals: number[] = [];
        for (let index = 0; index < 30; index++) {
          controller.signal.throwIfAborted();
          views.current?.position(100 + index * 55);
          const current = await frame();
          intervals.push(current - previous);
          previous = current;
        }
        results.push({
          input, ...draw, generateMs, readyMs, bytes: source.values.byteLength,
          fingerprint: source.fingerprint,
          frameMedianMs: percentile(intervals, 0.5),
          frameP95Ms: percentile(intervals, 0.95),
        });
        setMeasurements([...results]);
      }
      if (benchmark) {
        try {
          localStorage.setItem(resultKey, JSON.stringify({
            lightweight: lightweightVersion(), echarts: echartsVersion, measurements: results,
          }));
        } catch {
          setError("The measurements are visible here. Local storage is unavailable.");
        }
      }
    } catch (cause) {
      if (!controller.signal.aborted) setError(String(cause));
    } finally {
      if (task.current === controller) {
        setBusy(false);
        setProgress("");
      }
    }
  }

  async function loadHistory(until = 0, datasetId?: string, startup = false) {
    task.current?.abort();
    const controller = new AbortController();
    task.current = controller;
    setBusy(true);
    setError("");
    setProgress("Verifying local historical data…");
    try {
      const page = await invoke<HistoricalWindow | null>("read_market_window", { until, datasetId });
      controller.signal.throwIfAborted();
      if (!page) {
        if (startup) void run(10_000, false);
        else setError("No BTC/USDT history is imported.");
        return;
      }
      if (!views.current || !page.rows.length) throw new Error("Historical page is empty.");
      views.current.draw(page.rows, false);
      setCursor(null);
      setHistorical(page);
      setEnd(page.end);
      setMeasurements([]);
      fixture.current = null;
    } catch (cause) {
      if (!controller.signal.aborted) setError(String(cause));
    } finally {
      if (task.current === controller) {
        setBusy(false);
        setProgress("");
      }
    }
  }

  useEffect(() => {
    if (!priceHost.current || !analyticsHost.current) return;
    const instance = createViews(priceHost.current, analyticsHost.current, setCursor);
    views.current = instance;
    void loadHistory(0, undefined, true);
    return () => {
      task.current?.abort();
      task.current = null;
      fixture.current = null;
      instance.dispose();
      views.current = null;
    };
  }, []);

  function page(direction: number) {
    if (historical) {
      const until = direction < 0 ? historical.start : Math.min(historical.count, historical.end + windowLimit);
      void loadHistory(until, historical.id);
      return;
    }
    const source = fixture.current;
    if (source) showWindow(source, Math.min(source.count, Math.max(windowLimit, end + direction * windowLimit)));
  }

  const sourceCount = historical?.count ?? fixture.current?.count ?? 0;
  const start = historical?.start ?? Math.max(0, end - windowLimit);
  return (
    <section className="chart-lab" aria-label="Chart validation">
      <div className="chart-controls">
        {!historical && <button type="button" disabled={busy} onClick={() => void loadHistory()}>BTC/USDT history</button>}
        {(historical || !fixture.current) && <button type="button" disabled={busy} onClick={() => void run(size, false)}>Synthetic</button>}
        {!historical && <label>
          Synthetic observations{" "}
          <select value={size} disabled={busy} onChange={(event) => {
            const selected = fixtureSizes.find((value) => value === Number(event.target.value));
            if (selected) void run(selected, false);
          }}>
            {fixtureSizes.map((count) => <option key={count} value={count}>{countFormat.format(count)}</option>)}
          </select>
        </label>}
        <button type="button" disabled={busy || start <= 0} onClick={() => page(-1)}>Older</button>
        <button type="button" disabled={busy || end >= sourceCount} onClick={() => page(1)}>Newer</button>
        {!historical && <button type="button" disabled={busy} onClick={() => void run(size, true)}>Run scale checks</button>}
      </div>
      <p className="chart-status" role="status">
        {progress || (sourceCount ? `Rows ${countFormat.format(start + 1)}–${countFormat.format(end)} of ${countFormat.format(sourceCount)}` : error ? "No chart data loaded" : "Preparing charts…")}
      </p>
      {historical && <p className="chart-legend">
        Binance spot · BTC/USDT · 1 minute · {utc(historical.rows[0].time)} → {utc(historical.rows[historical.rows.length - 1].time)} UTC · {historical.id.slice(0, 12)}
      </p>}
      {error && <p role="alert" className="error">{error}</p>}
      <p className="chart-legend">
        {cursor ? `${utc(cursor.time)} UTC · close ${cursor.close.toFixed(2)} · drawdown ${cursor.drawdown.toFixed(2)}%` : historical ? "Candles · BTC volume" : "Synthetic candles · EMA 20 · volume"}
      </p>
      <div className="chart-price" ref={priceHost} aria-label="Candles, EMA and volume" />
      <p className="chart-legend">Drawdown (%)</p>
      <div className="chart-analytics" ref={analyticsHost} aria-label="Analytical drawdown chart" />
      <a className="chart-legend" href="https://www.tradingview.com/">Financial chart by TradingView</a>
      {measurements.length > 0 && (
        <table className="chart-measurements">
          <caption>Scale check results</caption>
          <thead><tr><th scope="col">Input</th><th scope="col">Plotted per chart</th><th scope="col">Frame p95 (ms)</th></tr></thead>
          <tbody>{measurements.map((result) => (
            <tr key={result.input}><td>{countFormat.format(result.input)}</td><td>{countFormat.format(result.rendered)}</td><td>{result.frameP95Ms.toFixed(1)}</td></tr>
          ))}</tbody>
        </table>
      )}
    </section>
  );
}
