type Ratio = [number, number];

export type TradeStatisticsSummary = { wins: number; losses: number; flat: number; open_position: boolean };
export type TradeMetrics = {
  closed_trade_count?: number;
  trade_win_rate?: Ratio | null;
  trade_expectancy?: string | null;
  average_trade_win?: string | null;
  average_trade_loss?: string | null;
  profit_factor?: Ratio | null;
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

export function TradeStatisticsDetails({ summary, metrics, quoteAsset }: {
  summary: TradeStatisticsSummary; metrics: TradeMetrics; quoteAsset?: string | null;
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
  </details>;
}
