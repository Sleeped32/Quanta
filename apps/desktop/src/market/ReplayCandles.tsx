import { invoke } from "@tauri-apps/api/core";
import { CandlestickSeries, ColorType, createChart, type IChartApi, type ISeriesApi, type UTCTimestamp } from "lightweight-charts";
import { useEffect, useRef, useState } from "react";
import type { Candle } from "./HistoricalReplay";

type ObservedCandle = { availableMs: number; candle: Candle };
type CandleView = { generation: number; position: number; rows: ObservedCandle[] };

export function ReplayCandles({ generation, position }: { generation: number; position: number }) {
  const element = useRef<HTMLDivElement>(null);
  const chartApi = useRef<IChartApi | null>(null);
  const series = useRef<ISeriesApi<"Candlestick"> | null>(null);
  const [view, setView] = useState<CandleView>();
  const [error, setError] = useState("");
  const rows = view && view.generation === generation && view.position <= position && position > 0
    ? view.rows : undefined;
  const visible = Boolean(rows?.length);

  useEffect(() => {
    let active = true;
    setError("");
    if (position === 0) {
      setView(undefined);
      return;
    }
    void invoke<ObservedCandle[]>("visible_replay_candles", { generation, position }).then(
      next => { if (active) setView({ generation, position, rows: next }); },
      () => { if (active) setError("Could not read the observed replay candles."); },
    );
    return () => { active = false; };
  }, [generation, position]);

  useEffect(() => {
    if (!visible || !element.current) return;
    const chart = createChart(element.current, {
      autoSize: true,
      localization: { locale: "en-GB" },
      layout: { background: { type: ColorType.Solid, color: "#2e3440" }, textColor: "#eceff4" },
      grid: { vertLines: { color: "#3b4252" }, horzLines: { color: "#3b4252" } },
      timeScale: { timeVisible: true, secondsVisible: false },
    });
    series.current = chart.addSeries(CandlestickSeries);
    chartApi.current = chart;
    return () => { series.current = null; chartApi.current = null; chart.remove(); };
  }, [visible]);

  useEffect(() => {
    if (!rows?.length || !series.current) return;
    series.current.setData(rows.map(({ candle }) => ({
      time: candle.openTimeMs / 1000 as UTCTimestamp,
      open: Number(candle.open), high: Number(candle.high), low: Number(candle.low), close: Number(candle.close),
    })));
    chartApi.current?.timeScale().fitContent();
  }, [rows]);

  return <section aria-label="Observed replay candle chart">
    <p role="status">{error || (rows?.length
      ? `${rows.length} available candles · UTC` : "Waiting for an available candle.")}</p>
    {visible && <div ref={element} style={{ height: 220, minWidth: 0 }} />}
  </section>;
}
