import { OrderLedger, type ReplayAccount } from "./ReplayAccount";

type ComparisonSide = { position: number; account: ReplayAccount };
export type ReplayComparisonResult = { manual: ComparisonSide; strategy: ComparisonSide };

export function ReplayComparison({ result, manualName, strategyName }: {
  result: ReplayComparisonResult;
  manualName: string;
  strategyName: string;
}) {
  const manual = result.manual.account;
  const strategy = result.strategy.account;
  const quote = manual.quoteAsset;
  const metrics = [
    { label: `Cash (${quote})`, manual: manual.cash, strategy: strategy.cash },
    { label: `Position (${manual.baseAsset})`, manual: manual.quantity, strategy: strategy.quantity },
    { label: `Market value (${quote})`, manual: manual.marketValue, strategy: strategy.marketValue },
    { label: `Equity (${quote})`, manual: manual.equity, strategy: strategy.equity },
    { label: `Realized P&L (${quote})`, manual: manual.realized, strategy: strategy.realized },
    { label: `Unrealized P&L (${quote})`, manual: manual.unrealized, strategy: strategy.unrealized },
    { label: "Submitted orders", manual: manual.orderCount, strategy: strategy.orderCount },
  ];

  return <section className="decision-inspector" aria-label="Saved replay comparison">
    <h3>Comparison at event {result.manual.position}</h3>
    <div className="decision-inspector__table">
      <table aria-label="Manual and strategy account balances">
        <thead><tr><th scope="col">Metric</th><th scope="col">Manual · {manualName}</th>
          <th scope="col">Strategy · {strategyName}</th></tr></thead>
        <tbody>{metrics.map(metric => <tr key={metric.label}>
          <th scope="row">{metric.label}</th><td>{metric.manual}</td><td>{metric.strategy}</td>
        </tr>)}</tbody>
      </table>
    </div>
    <details><summary>Manual orders</summary>
      {manual.orders.length ? <OrderLedger account={manual} /> : <p>No orders were submitted.</p>}
    </details>
    <details><summary>Strategy orders</summary>
      {strategy.orders.length ? <OrderLedger account={strategy} /> : <p>No orders were submitted.</p>}
    </details>
  </section>;
}
