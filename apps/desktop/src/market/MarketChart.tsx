import { Button } from "@quanta/desktop/ui";
import { invoke } from "@tauri-apps/api/core";
import { useEffect, useRef, useState } from "react";
import { AreaSeries, HistogramSeries, BarSeries, CandlestickSeries, ColorType, LineSeries,
  createChart, type UTCTimestamp } from "lightweight-charts";

type Indicator = {sma: string; lowest: string; highest: string; availableTimeMs: number};
type Row = {indicator: Indicator | null; openTimeMs: number; availableTimeMs: number; open: string; high: string; low: string; close: string; volume: string};
type Page = {offset: number; total: number; rows: Row[]};
type View = "Candles" | "OHLC" | "Line" | "Area";
const styles = {Candles: CandlestickSeries, OHLC: BarSeries, Line: LineSeries, Area: AreaSeries};

export function MarketChart({id, count}: {id: string; count: number}) {
  const element = useRef<HTMLDivElement>(null);
  const [volume, setVolume] = useState(true);
  const [overlay, setOverlay] = useState(true);
  const [view, setView] = useState<View>("Candles");
  const [offset, setOffset] = useState(Math.max(0, count - 240));
  const [cursor, setCursor] = useState<Row>();
  const [page, setPage] = useState<Page>();
  const [error, setError] = useState("");
  useEffect(() => {
    let active = true;
    setPage(undefined); setCursor(undefined); setError("");
    void invoke<Page>("chart_page", {id, offset, period: 20}).then(
      result => { if (active) setPage(result); },
      () => { if (active) setError("Could not read this chart page."); });
    return () => { active = false; };
  }, [id, offset]);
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
      if (volume) {
        const bars = chart.addSeries(HistogramSeries, {priceFormat: {type: "volume"}, color: "#81a1c1"}, 1);
        bars.setData(page.rows.map(row => ({time: row.openTimeMs / 1000 as UTCTimestamp, value: Number(row.volume)})));
        chart.panes()[1].setStretchFactor(0.3);
      }
      if (overlay) {
        const line = chart.addSeries(LineSeries, {color: "#ebcb8b", lineWidth: 2, priceLineVisible: false});
        line.setData(page.rows.map(row => row.indicator ? {time: row.openTimeMs / 1000 as UTCTimestamp,
          value: Number(row.indicator.sma)} : {time: row.openTimeMs / 1000 as UTCTimestamp}));
      }
      const byTime = new Map(page.rows.map(row => [row.openTimeMs / 1000, row]));
      chart.subscribeCrosshairMove(event => setCursor(typeof event.time === "number" ? byTime.get(event.time) : undefined));
      chart.timeScale().fitContent();
    } catch { setError("The chart could not render these candles."); }
    return () => chart.remove();
  }, [page, view, volume, overlay]);
  return <section aria-label="Historical price chart">
    <label>Price view <select value={view} onChange={e => setView(e.target.value as View)}>
      {Object.keys(styles).map(type => <option key={type}>{type}</option>)}
    </select></label>
    <label><input type="checkbox" checked={volume} onChange={e => setVolume(e.target.checked)}/>Volume</label>
    <label><input type="checkbox" checked={overlay} onChange={e => setOverlay(e.target.checked)}/>SMA 20</label>
    <p role="status">{error || (page ? page.rows.length ? `${page.rows.length} of ${page.total} candles · UTC` :
      "This version contains no completed candles." : "Loading chart…")}</p>
    <Button disabled={offset === 0} onClick={() => setOffset(n => Math.max(0, n - 240))}>Older</Button>
    <Button disabled={offset + 240 >= count} onClick={() => setOffset(n => Math.min(count - 240, n + 240))}>Newer</Button>
    {page?.rows.length ? <small> Rows {page.offset + 1}–{page.offset + page.rows.length}</small> : null}
    <p>{cursor ? new Date(cursor.openTimeMs).toISOString() + " · O " + cursor.open + " H " + cursor.high
      + " L " + cursor.low + " C " + cursor.close + " V " + cursor.volume : "Move over a candle to inspect its UTC time and OHLCV."}</p>
    <div ref={element} style={{height: 260, minWidth: 0}}/>
  </section>;
}
