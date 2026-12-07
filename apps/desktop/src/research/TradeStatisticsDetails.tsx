type Ratio = [number, number];

export type TradeStatisticsSummary = { wins: number; losses: number; flat: number; open_position: boolean };
export type ExcursionSummary = { open: { favorable: string; adverse: string } | null };
export type StreakSummary = { latest: { outcome: "win" | "loss"; count: number } | null };
export type TradeMetrics = {
  closed_trade_count?: number;
  trade_win_rate?: Ratio | null;
  trade_expectancy?: string | null;
  average_trade_win?: string | null;
  average_trade_loss?: string | null;
  profit_factor?: Ratio | null;
  mean_holding_period_ms?: Ratio | null;
  median_holding_period_ms?: Ratio | null;
  shortest_holding_period_ms?: number | null;
  longest_holding_period_ms?: number | null;
  open_position_age_ms?: number | null;
  maximum_favorable_excursion?: string | null;
  maximum_adverse_excursion?: string | null;
  longest_winning_streak?: number;
  longest_losing_streak?: number;
};

function ratio(value: Ratio | null | undefined, percent = false): string {
  if (!value) return "Unavailable";
  const number = value[0] / value[1];
  return percent ? (number * 100).toFixed(2) + "%" : number.toFixed(2);
}

function amount(value: string | null | undefined, unit?: string | null): string {
  if (value === null || value === undefined) return "Unavailable";
  const display = value.includes(".") ? value.replace(/0+$/, "").replace(/\.$/, "") : value;
  return unit ? `${display} ${unit}` : display;
}

function duration(value: Ratio | number | null | undefined): string {
  if (value === null || value === undefined) return "Unavailable";
  const milliseconds = typeof value === "number" ? value : value[0] / value[1];
  if (milliseconds < 1000) return `${milliseconds.toLocaleString()} ms`;
  const seconds = milliseconds / 1000;
  const days = Math.floor(seconds / 86400);
  const hours = Math.floor(seconds % 86400 / 3600);
  const minutes = Math.floor(seconds % 3600 / 60);
  const remainder = seconds % 60;
  return [days && `${days}d`, hours && `${hours}h`, minutes && `${minutes}m`,
    remainder && `${remainder.toLocaleString()}s`].filter(Boolean).join(" ");
}

export function TradeStatisticsDetails({ summary, streaks, metrics, quoteAsset }: {
  summary: TradeStatisticsSummary; streaks?: StreakSummary | null; metrics: TradeMetrics; quoteAsset?: string | null;
}) {
  return <details>
    <summary>Trade statistics</summary>
    <dl className="workspace-inspector">
      <dt>Closed trades</dt><dd>{metrics.closed_trade_count?.toLocaleString() ?? "Unavailable"}</dd>
      <dt>Outcomes</dt><dd>{summary.wins} won · {summary.losses} lost · {summary.flat} flat</dd>
      <dt>Win rate</dt><dd>{ratio(metrics.trade_win_rate, true)}</dd>
      <dt>Net expectancy per trade</dt><dd>{amount(metrics.trade_expectancy, quoteAsset)}</dd>
      <dt>Average win</dt><dd>{amount(metrics.average_trade_win, quoteAsset)}</dd>
      <dt>Average loss</dt><dd>{amount(metrics.average_trade_loss, quoteAsset)}</dd>
      <dt>Profit factor</dt><dd>{ratio(metrics.profit_factor)}</dd>
    </dl>
    {summary.open_position && <p>One position remains open at the final mark.</p>}
    {metrics.mean_holding_period_ms !== undefined && <details>
      <summary>Holding periods</summary>
      <dl className="workspace-inspector">
        <dt>Mean</dt><dd>{duration(metrics.mean_holding_period_ms)}</dd>
        <dt>Median</dt><dd>{duration(metrics.median_holding_period_ms)}</dd>
        <dt>Shortest</dt><dd>{duration(metrics.shortest_holding_period_ms)}</dd>
        <dt>Longest</dt><dd>{duration(metrics.longest_holding_period_ms)}</dd>
        {summary.open_position && <><dt>Open position age</dt><dd>{duration(metrics.open_position_age_ms)}</dd></>}
      </dl>
    </details>}
    {streaks && <details>
      <summary>Trade streaks</summary>
      <dl className="workspace-inspector">
        <dt>Longest winning streak</dt><dd>{metrics.longest_winning_streak?.toLocaleString()}</dd>
        <dt>Longest losing streak</dt><dd>{metrics.longest_losing_streak?.toLocaleString()}</dd>
        <dt>Latest completed streak</dt>
        <dd>{streaks.latest ? `${streaks.latest.count.toLocaleString()} in a row · ${streaks.latest.outcome === "win" ? "winning" : "losing"}` : "None"}</dd>
      </dl>
    </details>}
  </details>;
}

export function TradeExcursionDetails({ summary, metrics, quoteAsset }: {
  summary: ExcursionSummary; metrics: TradeMetrics; quoteAsset?: string | null;
}) {
  return <details>
    <summary>Trade excursions</summary>
    <dl className="workspace-inspector">
      <dt>Maximum favourable excursion</dt><dd>{amount(metrics.maximum_favorable_excursion, quoteAsset)}</dd>
      <dt>Maximum adverse excursion</dt><dd>{amount(metrics.maximum_adverse_excursion, quoteAsset)}</dd>
      {summary.open && <>
        <dt>Open position favourable excursion</dt><dd>{amount(summary.open.favorable, quoteAsset)}</dd>
        <dt>Open position adverse excursion</dt><dd>{amount(summary.open.adverse, quoteAsset)}</dd>
      </>}
    </dl>
    <p>Observed at settled fills and available closes.</p>
  </details>;
}
