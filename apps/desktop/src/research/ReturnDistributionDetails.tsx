import { useState } from "react";
import "./returnDistribution.css";

type Bucket = { lower: string; upper: string; count: number; upper_inclusive: boolean };

export type ReturnDistribution = {
  count: number; negative: number; zero: number; positive: number;
  minimum: string | null; first_quartile: string | null; median: string | null;
  third_quartile: string | null; maximum: string | null; bins: Bucket[];
};

function formatReturn(value: string | null): string {
  if (value === null) return "Unavailable";
  const percent = Number(value) * 100;
  return (percent !== 0 && Math.abs(percent) < 0.001 ? percent.toExponential(2) : percent.toFixed(3)) + "%";
}

function interval(bin: Bucket): string {
  if (bin.lower === bin.upper) return formatReturn(bin.lower);
  return `[${formatReturn(bin.lower)}, ${formatReturn(bin.upper)}${bin.upper_inclusive ? "]" : ")"}`;
}

export function ReturnDistributionDetails({ distribution }: { distribution: ReturnDistribution }) {
  const { bins } = distribution;
  const [selected, setSelected] = useState(() => bins.findIndex(bin => bin.count > 0));
  const bucket = bins[selected];
  const countText = (count: number) => `${count.toLocaleString()} ${count === 1 ? "return" : "returns"}`;
  const tallest = Math.max(1, ...bins.map(bin => bin.count));
  return <details className="return-distribution">
    <summary>Return distribution</summary>
    {distribution.count === 0 ? <p>No eligible bar returns.</p> : <>
      <p>{distribution.count.toLocaleString()} bar {distribution.count === 1 ? "return" : "returns"} · {distribution.negative.toLocaleString()} negative · {
        distribution.zero.toLocaleString()} flat · {distribution.positive.toLocaleString()} positive</p>
      <div className="return-distribution__plot" role="group" aria-label="Bar-return histogram">
        {bins.map((bin, index) => <button key={index} type="button"
          aria-pressed={selected === index} aria-label={`${interval(bin)} · ${countText(bin.count)}`}
          data-sign={Number(bin.upper) <= 0 && Number(bin.lower) < 0 ? "negative" : Number(bin.lower) >= 0 && Number(bin.upper) > 0 ? "positive" : "mixed"}
          onClick={() => setSelected(index)}>
          <span style={{ height: `${Math.max(2, bin.count / tallest * 100)}%` }} />
        </button>)}
      </div>
      {bucket && <p role="status">{interval(bucket)} · {countText(bucket.count)}</p>}
      <dl className="workspace-inspector">
        <dt>Minimum</dt><dd>{formatReturn(distribution.minimum)}</dd>
        <dt>25th percentile</dt><dd>{formatReturn(distribution.first_quartile)}</dd>
        <dt>Median</dt><dd>{formatReturn(distribution.median)}</dd>
        <dt>75th percentile</dt><dd>{formatReturn(distribution.third_quartile)}</dd>
        <dt>Maximum</dt><dd>{formatReturn(distribution.maximum)}</dd>
      </dl>
    </>}
  </details>;
}
