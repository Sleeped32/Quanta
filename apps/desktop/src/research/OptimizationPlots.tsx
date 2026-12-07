import { Button } from "@quanta/desktop/ui";
import { useState } from "react";
import { axisRange, controlsFor, heatmapFor, type Observation } from "./optimizationPlots";
import "./optimizationPlots.css";

export type PlotPoint = { x: number; y: number; resultId: string; label: string; frontier?: boolean };
const percentFormat = new Intl.NumberFormat(undefined, { style: "percent", maximumFractionDigits: 2 });
export const formatPlotPercent = (value: number) => percentFormat.format(value);
const labelFor = (name: string) => name.replace(/_/g, " ");

export function OutcomePlot({ title, xLabel, yLabel, points, xFormat, xBounds, xFloor, onOpen }: {
  title: string; xLabel: string; yLabel: string; points: PlotPoint[];
  xFormat: (value: number) => string;
  xBounds?: [number, number]; xFloor?: number;
  onOpen: (id: string) => void;
}) {
  const usable = points.filter(point => Number.isFinite(point.x) && Number.isFinite(point.y));
  if (usable.length === 0) return null;
  const [lowX, highX] = xBounds ?? axisRange(usable.map(point => point.x), xFloor);
  const [lowY, highY] = axisRange(usable.map(point => point.y));
  const grouped = new Map<string, PlotPoint[]>();
  for (const point of usable) {
    const key = `${point.x}:${point.y}`;
    grouped.set(key, [...(grouped.get(key) ?? []), point]);
  }

  return <figure className="optimization-plot" aria-label={title}>
    <figcaption>{title}</figcaption>
    <div className="optimization-plot__axis-title">{yLabel}</div>
    <div className="optimization-plot__body">
      <div className="optimization-plot__ticks">
        <span>{formatPlotPercent(highY)}</span><span>{formatPlotPercent((lowY + highY) / 2)}</span>
        <span>{formatPlotPercent(lowY)}</span>
      </div>
      <div className="optimization-plot__chart">
        <div className="optimization-plot__points">
          {[...grouped.entries()].map(([key, group]) => {
            const [point] = group;
            const label = group.length > 1 ? `${point.label} · ${group.length} overlapping trials` : point.label;
            return <button type="button" key={key} className="optimization-plot__point"
              data-frontier={point.frontier} title={label} aria-label={label}
              style={{ left: `${100 * (point.x - lowX) / (highX - lowX)}%`,
                bottom: `${100 * (point.y - lowY) / (highY - lowY)}%` }}
              onClick={() => onOpen(point.resultId)}>{group.length > 1 && group.length}</button>;
          })}
        </div>
      </div>
      <div />
      <div className="optimization-plot__horizontal">
        <span>{xFormat(lowX)}</span><span>{xLabel}</span><span>{xFormat(highX)}</span>
      </div>
    </div>
  </figure>;
}

export function OptimizationHeatmap({ points, onOpen }: { points: Observation[]; onOpen: (id: string) => void }) {
  const parameters = Object.keys(points[0]?.parameters ?? {}).sort();
  const [left, setLeft] = useState(parameters[0]);
  const [right, setRight] = useState(parameters[1]);
  const [slice, setSlice] = useState("");
  if (parameters.length < 2) return null;

  const selects = [...new Map(points.map(point => {
    const fields = controlsFor(point, left, right);
    return [JSON.stringify(fields), fields] as const;
  })).entries()];
  const [key, controls] = selects.find(([id]) => id === slice) ?? selects[0];
  const grid = heatmapFor(points, left, right, controls);
  const maxMagnitude = Math.max(...points.map(point => Math.abs(Number(point.netReturn)))) || 1;

  return <section aria-label="Parameter heatmap" className="optimization-plot">
    <h5>Parameter heatmap</h5>
    <label>Columns <select value={left} onChange={event => {
      if (event.currentTarget.value === right) setRight(left);
      setLeft(event.currentTarget.value);
      setSlice("");
    }}>{parameters.map(parameter => <option key={parameter} value={parameter}>{labelFor(parameter)}</option>)}</select></label>
    <label>Rows <select value={right} onChange={event => {
      if (event.currentTarget.value === left) setLeft(right);
      setRight(event.currentTarget.value);
      setSlice("");
    }}>{parameters.map(parameter => <option key={parameter} value={parameter}>{labelFor(parameter)}</option>)}</select></label>
    {Object.keys(controls).length > 0 && <label>Fixed parameters <select value={key} onChange={event => setSlice(event.currentTarget.value)}>
      {selects.map(([id, fields]) => <option key={id} value={id}>
        {Object.entries(fields).map(([name, value]) => `${labelFor(name)} ${value}`).join(" · ")}
      </option>)}
    </select></label>}
    <div className="decision-inspector__table">
      <table aria-label="Net return by parameter values">
        <thead><tr><th scope="col">{labelFor(right)} / {labelFor(left)}</th>
          {grid.columns.map(column => <th scope="col" key={column}>{column}</th>)}</tr></thead>
        <tbody>{grid.rows.map(row => <tr key={row.level}><th scope="row">{row.level}</th>
          {row.cells.map((point, index) => {
            const gain = point ? Number(point.netReturn) : 0;
            const tint = gain < 0 ? "200 83 93" : "42 160 130";
            const alpha = point ? 0.58 * Math.min(1, Math.abs(gain) / maxMagnitude) : 0;
            return <td key={grid.columns[index]} style={{ backgroundColor: `rgb(${tint} / ${alpha})` }}>
              {point ? <Button onClick={() => onOpen(point.resultId)}>{formatPlotPercent(gain)}</Button>
                : <span aria-label="No saved trial">—</span>}
            </td>;
          })}
        </tr>)}</tbody>
      </table>
    </div>
  </section>;
}
