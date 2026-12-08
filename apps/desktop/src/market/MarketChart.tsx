import { Button } from "@quanta/desktop/ui";
import { invoke } from "@tauri-apps/api/core";
import { useEffect, useRef, useState } from "react";
import { AreaSeries, HistogramSeries, BarSeries, CandlestickSeries, ColorType, LineSeries,
  createChart, createSeriesMarkers, type UTCTimestamp } from "lightweight-charts";

type Indicator = Record<Metric, string> & {availableTimeMs: number};
type Row = {indicator: Indicator | null; openTimeMs: number; availableTimeMs: number; open: string; high: string; low: string; close: string; volume: string};
type Page = {offset: number; total: number; rows: Row[]};
import { defaults, metricLabels, periods, readSettings, saveSettings, type View, type Metric } from "./chartSettings";
const styles = {Candles: CandlestickSeries, OHLC: BarSeries, Line: LineSeries, Area: AreaSeries};

export type ChartFocus = { openMs: number; label: string };

export function MarketChart({id, count, focus}: {id: string; count?: number; focus?: ChartFocus}) {
  const element = useRef<HTMLDivElement>(null);
  const configKey = "quanta.chart.version." + id;
  const [initial] = useState(() => readSettings(configKey) ?? defaults);
  const [slot, setSlot] = useState("1");
  const [notice, setNotice] = useState("");
  const [period, setPeriod] = useState(initial.period);
  const [metric, setMetric] = useState<Metric>(initial.metric);
  const [volume, setVolume] = useState(initial.volume);
  const [overlay, setOverlay] = useState(initial.overlay);
  const [view, setView] = useState<View>(initial.view);
  const [offset, setOffset] = useState(Math.max(0, (count ?? 0) - 240));
  const [focusOpenMs, setFocusOpenMs] = useState(focus?.openMs);
  const [cursor, setCursor] = useState<Row>();
  const [page, setPage] = useState<Page>();
  const [error, setError] = useState("");
  useEffect(() => {
    let active = true;
    setPage(undefined); setCursor(undefined); setError("");
    void invoke<Page>("chart_page", {id, offset, period, focusOpenMs}).then(
      result => { if (active) setPage(result); },
      () => { if (active) setError("Could not read this chart page."); });
    return () => { active = false; };
  }, [id, offset, period, focusOpenMs]);
  useEffect(() => {
    if (!page?.rows.length || !element.current) return;
    const chart = createChart(element.current, {
      autoSize: true, localization: {locale: "en-GB"},
      layout: {background: {type: ColorType.Solid, color: "#2e3440"}, textColor: "#eceff4"},
      grid: {vertLines: {color: "#3b4252"}, horzLines: {color: "#3b4252"}},
      timeScale: {timeVisible: true, secondsVisible: false},
    });
    try {
      const series = chart.addSeries(styles[view]);
      series.setData(page.rows.map(row => ({
        time: row.openTimeMs / 1000 as UTCTimestamp, open: Number(row.open), high: Number(row.high),
        low: Number(row.low), close: Number(row.close), value: Number(row.close),
      })));
      if (focus && page.rows.some(row => row.openTimeMs === focus.openMs)) {
        createSeriesMarkers(series, [{
          time: focus.openMs / 1000 as UTCTimestamp,
          position: "aboveBar", color: "#ebcb8b", shape: "arrowDown", text: focus.label,
        }]);
      }
      if (volume) {
        const bars = chart.addSeries(HistogramSeries, {priceFormat: {type: "volume"}, color: "#81a1c1"}, 1);
        bars.setData(page.rows.map(row => ({time: row.openTimeMs / 1000 as UTCTimestamp, value: Number(row.volume)})));
        chart.panes()[1].setStretchFactor(0.3);
      }
      if (overlay) {
        const line = chart.addSeries(LineSeries, {color: "#ebcb8b", lineWidth: 2, priceLineVisible: false});
        line.setData(page.rows.map(row => row.indicator ? {time: row.openTimeMs / 1000 as UTCTimestamp,
          value: Number(row.indicator[metric])} : {time: row.openTimeMs / 1000 as UTCTimestamp}));
      }
      const byTime = new Map(page.rows.map(row => [row.openTimeMs / 1000, row]));
      chart.subscribeCrosshairMove(event => setCursor(typeof event.time === "number" ? byTime.get(event.time) : undefined));
      chart.timeScale().fitContent();
    } catch { setError("The chart could not render these candles."); }
    return () => chart.remove();
  }, [page, view, volume, overlay, metric, focus]);
  function save(key: string) {
    try { saveSettings(key, {view, period, metric, volume, overlay}); setNotice("Chart settings saved."); }
    catch {setNotice("Chart settings could not be saved.");}
  }
  function move(next: number) {
    setFocusOpenMs(undefined);
    setOffset(next);
  }
  const displayedOffset = page?.offset ?? offset;
  const total = page?.total ?? count ?? 0;
  return <section aria-label="Historical price chart">
    <label>Price view <select value={view} onChange={e => setView(e.target.value as View)}>
      {Object.keys(styles).map(type => <option key={type}>{type}</option>)}
    </select></label>
    <label><input type="checkbox" checked={volume} onChange={e => setVolume(e.target.checked)}/>Volume</label>
    <label><input type="checkbox" checked={overlay} onChange={e => setOverlay(e.target.checked)}/>Indicator</label>
    <details><summary>Indicator playground</summary>
      <label>Calculation <select value={metric} onChange={e => setMetric(e.target.value as typeof metric)}>
        {Object.entries(metricLabels).map(([key, label]) => <option key={key} value={key}>{label}</option>)}
      </select></label>
      <label>Period <select value={period} onChange={e => setPeriod(Number(e.target.value))}>
        {periods.map(n => <option key={n}>{n}</option>)}</select></label>
      <p>{period} consecutive completed closes. A gap restarts warm-up.</p>
      {metric.startsWith("bollinger_") && <p>Bands sit two population standard deviations from the mean.</p>}
      {cursor && <output>{cursor.indicator ? cursor.indicator[metric] + " · available " +
        new Date(cursor.indicator.availableTimeMs).toISOString() : "Warming up"}</output>}
    </details>
    <p role="status">{error || (page ? page.rows.length ? `${page.rows.length} of ${page.total} candles · UTC` :
      "This version contains no completed candles." : "Loading chart…")}</p>
    <Button disabled={!page || displayedOffset === 0} onClick={() => move(Math.max(0, displayedOffset - 240))}>Older</Button>
    <Button disabled={!page || displayedOffset + 240 >= total}
      onClick={() => move(Math.min(total - 240, displayedOffset + 240))}>Newer</Button>
    {page?.rows.length ? <small> Rows {page.offset + 1}–{page.offset + page.rows.length}</small> : null}
    <p>{cursor ? new Date(cursor.openTimeMs).toISOString() + " · O " + cursor.open + " H " + cursor.high
      + " L " + cursor.low + " C " + cursor.close + " V " + cursor.volume : "Move over a candle to inspect its UTC time and OHLCV."}</p>
    <div ref={element} style={{height: 260, minWidth: 0}}/>
    <details><summary>Chart settings</summary>
      <Button onClick={() => save(configKey)}>Save for this version</Button>
      <label>Template <select value={slot} onChange={e => setSlot(e.target.value)}>
        {["1","2","3"].map(n => <option key={n}>{n}</option>)}</select></label>
      <Button onClick={() => save("quanta.chart.template." + slot)}>Save template</Button>
      <Button onClick={() => {
        const t = readSettings("quanta.chart.template." + slot);
        if (!t) {setNotice("Template is empty or unreadable."); return;}
        setView(t.view); setMetric(t.metric); setPeriod(t.period); setOverlay(t.overlay); setVolume(t.volume);
        setNotice("Template applied.");
      }}>Apply template</Button>
      <p role="status">{notice}</p>
    </details>
  </section>;
}
