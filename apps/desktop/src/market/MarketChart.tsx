import { invoke } from "@tauri-apps/api/core";
import { useEffect, useRef, useState } from "react";
import { AreaSeries, BarSeries, CandlestickSeries, ColorType, LineSeries,
  createChart, type UTCTimestamp } from "lightweight-charts";

type Row = {openTimeMs: number; availableTimeMs: number; open: string; high: string; low: string; close: string; volume: string};
type Page = {offset: number; total: number; rows: Row[]};
type View = "Candles" | "OHLC" | "Line" | "Area";
const styles = {Candles: CandlestickSeries, OHLC: BarSeries, Line: LineSeries, Area: AreaSeries};

export function MarketChart({id, count}: {id: string; count: number}) {
  const element = useRef<HTMLDivElement>(null);
  const [view, setView] = useState<View>("Candles");
  const [page, setPage] = useState<Page>();
  const [error, setError] = useState("");
  useEffect(() => {
    let active = true;
    setPage(undefined); setError("");
    void invoke<Page>("chart_page", {id, offset: Math.max(0, count - 240)}).then(
      result => { if (active) setPage(result); },
      () => { if (active) setError("Could not read this chart page."); });
    return () => { active = false; };
  }, [id, count]);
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
      chart.timeScale().fitContent();
    } catch { setError("The chart could not render these candles."); }
    return () => chart.remove();
  }, [page, view]);
  return <section aria-label="Historical price chart">
    <label>Price view <select value={view} onChange={e => setView(e.target.value as View)}>
      {Object.keys(styles).map(type => <option key={type}>{type}</option>)}
    </select></label>
    <p role="status">{error || (page ? page.rows.length ? `${page.rows.length} of ${page.total} candles · UTC` :
      "This version contains no completed candles." : "Loading chart…")}</p>
    <div ref={element} style={{height: 260, minWidth: 0}}/>
  </section>;
}
