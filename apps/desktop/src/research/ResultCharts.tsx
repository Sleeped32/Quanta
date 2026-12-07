import { invoke } from "@tauri-apps/api/core";
import { Button } from "@quanta/desktop/ui";
import { AreaSeries, ColorType, LineSeries, createChart, type UTCTimestamp } from "lightweight-charts";
import { useEffect, useRef, useState } from "react";

type Point = { at_ms: number; equity: string; drawdown: [number, number] | null };
type ChartData = { total: number; points: Point[] };
const time = (point: Point) => point.at_ms / 1000 as UTCTimestamp;
const depth = ([numerator, denominator]: [number, number]) => numerator / denominator * 100;

export function ResultCharts({ id, quoteAsset }: { id: string; quoteAsset?: string | null }) {
  const element = useRef<HTMLDivElement>(null);
  const controls = useRef<{ focus: (point: Point) => void; reset: () => void }>(null);
  const [open, setOpen] = useState(false);
  const [data, setData] = useState<ChartData>();
  const [cursor, setCursor] = useState(0);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!open || data) return;
    let active = true;
    void invoke<ChartData>("experiment_chart", { id }).then(response => {
      if (!active) return;
      setCursor(Math.max(0, response.points.length - 1));
      setData(response);
    }, () => { if (active) setError("Could not read analytical charts from the saved result."); });
    return () => { active = false; };
  }, [id, open, data]);

  useEffect(() => {
    if (!open || !element.current || !data?.points.length) return;
    const chart = createChart(element.current, {
      autoSize: true,
      localization: { locale: "en-GB" },
      layout: { background: { type: ColorType.Solid, color: "#2e3440" }, textColor: "#eceff4" },
      grid: { vertLines: { color: "#3b4252" }, horzLines: { color: "#3b4252" } },
      timeScale: { timeVisible: true, secondsVisible: false },
    });
    try {
      const equity = chart.addSeries(LineSeries, { color: "#88c0d0", lineWidth: 2, priceLineVisible: false });
      equity.setData(data.points.map(point => ({ time: time(point), value: Number(point.equity) })));
      if (data.points.some(point => point.drawdown !== null)) {
        const drawdown = chart.addSeries(AreaSeries, {
          lineColor: "#bf616a", topColor: "#bf616a80", bottomColor: "#bf616a15",
          invertFilledArea: true, priceLineVisible: false, priceFormat: { type: "percent" },
        }, 1);
        drawdown.setData(data.points.map(point => point.drawdown
          ? { time: time(point), value: -depth(point.drawdown) }
          : { time: time(point) }));
        chart.panes()[1].setStretchFactor(0.55);
      }
      const indices = new Map(data.points.map((point, index) => [time(point), index]));
      chart.subscribeCrosshairMove(event => {
        const index = typeof event.time === "number" ? indices.get(event.time) : undefined;
        if (index !== undefined) setCursor(index);
      });
      controls.current = {
        focus: point => chart.setCrosshairPosition(Number(point.equity), time(point), equity),
        reset: () => chart.timeScale().fitContent(),
      };
      controls.current.reset();
    } catch {
      setError("The analytical charts could not render these marks.");
    }
    return () => {
      controls.current = null;
      chart.remove();
    };
  }, [open, data]);

  const current = data?.points[cursor];
  return <details onToggle={event => {
    setError("");
    setOpen(event.currentTarget.open);
  }}>
    <summary>Equity and drawdown charts</summary>
    {error ? <p role="status">{error}</p> : !data ? <p role="status">Loading chart marks…</p>
      : !current ? <p>No equity marks in this result.</p> : <>
        <p>{data.points.length.toLocaleString()} of {data.total.toLocaleString()} equity marks · UTC</p>
        <Button onClick={() => controls.current?.reset()}>Reset chart view</Button>
        <div ref={element} role="img" aria-label="Marked equity and drawdown over replay time" style={{ height: 310, minWidth: 0 }} />
        <label>Inspect chart mark <input type="range" min={0} max={data.points.length - 1} value={cursor}
          aria-valuetext={new Date(current.at_ms).toISOString()} onChange={event => {
            const index = event.currentTarget.valueAsNumber;
            setCursor(index);
            controls.current?.focus(data.points[index]);
          }} /></label>
        <output>{new Date(current.at_ms).toISOString()} · Equity {current.equity}{quoteAsset ? ` ${quoteAsset}` : ""}
          {current.drawdown && ` · Drawdown ${depth(current.drawdown).toFixed(2)}%`}</output>
      </>}
  </details>;
}
