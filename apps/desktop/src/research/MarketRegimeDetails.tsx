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
