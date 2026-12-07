type Trend = "up" | "down" | "range" | "unclassified";
type Volatility = "high" | "low" | "unclassified";

export type MarketRegimes = {
  policy: { lookbackReturns: number; trendThresholdBps: number; volatilityThresholdBps: number };
  latest: { at_ms: number; trend: Trend; volatility: Volatility } | null;
  trendCounts: Partial<Record<Trend, number>>;
  volatilityCounts: Partial<Record<Volatility, number>>;
};

const trendLabel: Record<Trend, string> = {
  up: "Uptrend", down: "Downtrend", range: "Range", unclassified: "Unclassified",
};
const volatilityLabel: Record<Volatility, string> = {
  high: "High", low: "Low", unclassified: "Unclassified",
};

export function MarketRegimeDetails({ regimes }: { regimes: MarketRegimes }) {
  const { policy, latest, trendCounts, volatilityCounts } = regimes;
  return <details>
    <summary>Market regimes</summary>
    <dl className="workspace-inspector">
      <dt>Latest trend</dt><dd>{latest ? trendLabel[latest.trend] : "Unavailable"}</dd>
      <dt>Latest volatility</dt><dd>{latest ? volatilityLabel[latest.volatility] : "Unavailable"}</dd>
      <dt>Trend closes</dt>
      <dd>{trendCounts.up ?? 0} up · {trendCounts.down ?? 0} down · {trendCounts.range ?? 0} range · {trendCounts.unclassified ?? 0} unclassified</dd>
      <dt>Volatility closes</dt>
      <dd>{volatilityCounts.high ?? 0} high · {volatilityCounts.low ?? 0} low · {volatilityCounts.unclassified ?? 0} unclassified</dd>
    </dl>
    <p>{policy.lookbackReturns} consecutive returns · {policy.trendThresholdBps} bp trend threshold · {policy.volatilityThresholdBps} bp mean absolute return threshold</p>
  </details>;
}

export type RegimePerformance = {
  rows: {
    trend: Trend;
    volatility: Volatility;
    bars: number;
    bar_pnl: string;
    mean_bar_return: string | null;
    closed_trades: number;
    closed_trade_pnl: string;
  }[];
};

export function RegimePerformanceDetails({ performance, quoteAsset }: {
  performance: RegimePerformance; quoteAsset?: string | null;
}) {
  return <details>
    <summary>Performance by regime</summary>
    {performance.rows.length === 0 ? <p>No eligible returns or completed trades.</p> : <table>
      <caption>{quoteAsset ? `P&L in ${quoteAsset}` : "Regime returns and trade outcomes"}</caption>
      <thead><tr>
        <th scope="col">Trend / volatility</th><th scope="col">Bars</th><th scope="col">Mean return</th>
        <th scope="col">Bar P&L</th><th scope="col">Trades</th><th scope="col">Trade P&L</th>
      </tr></thead>
      <tbody>{performance.rows.map(row => <tr key={`${row.trend}/${row.volatility}`}>
        <th scope="row">{trendLabel[row.trend]}{row.trend !== "unclassified" && ` / ${volatilityLabel[row.volatility]}`}</th>
        <td>{row.bars}</td>
        <td>{row.mean_bar_return === null ? "Unavailable" : (Number(row.mean_bar_return) * 100).toFixed(2) + "%"}</td>
        <td>{row.bar_pnl}</td><td>{row.closed_trades}</td><td>{row.closed_trade_pnl}</td>
      </tr>)}</tbody>
    </table>}
    <p>Bars use the regime at the starting close. Trades use the regime at the entry fill.</p>
  </details>;
}
