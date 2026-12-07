export type CostMetrics = {
  fees: string;
  buy_execution_fees?: string;
  sell_execution_fees?: string;
  buy_execution_slippage?: string;
  sell_execution_slippage?: string;
  execution_slippage?: string;
  total_execution_cost?: string;
};

export function CostAttributionDetails({ metrics, quoteAsset }: {
  metrics: CostMetrics; quoteAsset?: string | null;
}) {
  if (metrics.total_execution_cost === undefined) return null;
  return <details>
    <summary>Execution costs</summary>
    <p>Total {metrics.total_execution_cost}{quoteAsset ? ` ${quoteAsset}` : ""}</p>
    <table>
      <caption>{quoteAsset ? `Costs in ${quoteAsset}` : "Costs by side"}</caption>
      <thead><tr><th scope="col">Side</th><th scope="col">Fees</th><th scope="col">Slippage</th></tr></thead>
      <tbody>
        <tr><th scope="row">Buys</th><td>{metrics.buy_execution_fees}</td><td>{metrics.buy_execution_slippage}</td></tr>
        <tr><th scope="row">Sells</th><td>{metrics.sell_execution_fees}</td><td>{metrics.sell_execution_slippage}</td></tr>
        <tr><th scope="row">Total</th><td>{metrics.fees}</td><td>{metrics.execution_slippage}</td></tr>
      </tbody>
    </table>
    <p>Slippage uses the same filled quantity at the reference open.</p>
  </details>;
}
