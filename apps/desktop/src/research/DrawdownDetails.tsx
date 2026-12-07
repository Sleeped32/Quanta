import { Button } from "@quanta/desktop/ui";
import type { ChartFocus } from "../market/MarketChart";

type Episode = {
  peak_ms: number; trough_ms: number; end_ms: number; recovered_ms: number | null;
  depth: [number, number]; duration_ms: number;
  trough_source_open_ms?: number | null;
};

export type DrawdownSummary = {
  count: number; deepest: Episode | null; longest: Episode | null; open: Episode | null;
};

function elapsed(milliseconds: number): string {
  const seconds = Math.floor(milliseconds / 1000);
  const days = Math.floor(seconds / 86400);
  const hours = Math.floor(seconds % 86400 / 3600);
  const minutes = Math.floor(seconds % 3600 / 60);
  return [days && `${days}d`, hours && `${hours}h`, minutes && `${minutes}m`, seconds % 60 && `${seconds % 60}s`]
    .filter(Boolean).join(" ") || "0s";
}

const time = (timestamp: number) => new Date(timestamp).toISOString();

export function DrawdownDetails({ summary, evidenceId, onChart }: {
  summary: DrawdownSummary; evidenceId?: string; onChart?: (focus: ChartFocus) => void;
}) {
  const { count, deepest, longest, open } = summary;
  return <details id={evidenceId}>
    <summary>Drawdown analysis</summary>
    {!deepest || !longest ? <p>No drawdown episodes.</p> : <dl className="workspace-inspector">
      <dt>Drawdown episodes</dt><dd>{count.toLocaleString()}</dd>
      <dt>Deepest drawdown</dt><dd>{(deepest.depth[0] / deepest.depth[1] * 100).toFixed(2)}%</dd>
      <dt>Peak</dt><dd>{time(deepest.peak_ms)}</dd>
      <dt>Trough</dt><dd>{time(deepest.trough_ms)}
        {deepest.trough_source_open_ms != null && onChart && <Button onClick={() => {
          if (deepest.trough_source_open_ms != null) onChart({ openMs: deepest.trough_source_open_ms, label: "Drawdown trough" });
        }}>Show trough on price chart</Button>}
      </dd>
      <dt>Recovery</dt><dd>{deepest.recovered_ms === null ? "Still open at the final mark" : time(deepest.recovered_ms)}</dd>
      <dt>Longest peak-to-recovery or end</dt><dd>{elapsed(longest.duration_ms)}</dd>
      {open && <><dt>Open drawdown at the final mark</dt><dd>
        {elapsed(open.duration_ms)} since peak at {time(open.peak_ms)}
      </dd></>}
    </dl>}
  </details>;
}
