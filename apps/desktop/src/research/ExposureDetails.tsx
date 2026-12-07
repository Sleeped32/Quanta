import { formatDuration } from "./formatDuration";

type Ratio = [number, number];

export type ExposureMetrics = {
  invested_duration_ms?: number;
  exposure_duration_ms?: number;
  time_in_market?: Ratio | null;
  mean_gross_exposure?: string | null;
  peak_gross_exposure?: Ratio | null;
  exposure_mark_count?: number;
};

function percentage(value: Ratio | string | null | undefined): string {
  if (value == null) return "Unavailable";
  const ratio = typeof value === "string" ? Number(value) : value[0] / value[1];
  return ratio.toLocaleString(undefined, { style: "percent", maximumFractionDigits: 2 });
}

export function ExposureDetails({ metrics }: { metrics: ExposureMetrics }) {
  if (metrics.exposure_mark_count === undefined) return null;
  return <details>
    <summary>Market exposure</summary>
    <dl className="workspace-inspector">
      <dt>Time in market</dt><dd>{percentage(metrics.time_in_market)}</dd>
      <dt>Invested duration</dt><dd>{formatDuration(metrics.invested_duration_ms)} of {formatDuration(metrics.exposure_duration_ms)}</dd>
      <dt>Mean gross exposure</dt><dd>{percentage(metrics.mean_gross_exposure)}</dd>
      <dt>Peak gross exposure</dt><dd>{percentage(metrics.peak_gross_exposure)}</dd>
      <dt>Closing marks used</dt><dd>{metrics.exposure_mark_count.toLocaleString()}</dd>
    </dl>
  </details>;
}
