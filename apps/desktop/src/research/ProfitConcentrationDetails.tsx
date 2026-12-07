type Ratio = [number, number];

export type ConcentrationMetrics = {
  largest_winning_trade_share?: Ratio | null;
  top_five_winning_trades_share?: Ratio | null;
  top_decile_winning_trades_share?: Ratio | null;
};

export type ProfitConcentration = {
  winnerCount: number;
  positivePnl: string;
  topDecileCount: number;
  largest: { exit_order_id: number; exit_ms: number; net_pnl: string }[];
};

function share(value: Ratio | null | undefined): string {
  return value ? (value[0] / value[1]).toLocaleString(undefined, { style: "percent", maximumFractionDigits: 2 }) : "Unavailable";
}

export function ProfitConcentrationDetails({ summary, metrics, quoteAsset, evidenceId }: {
  summary: ProfitConcentration; metrics: ConcentrationMetrics; quoteAsset?: string | null; evidenceId?: string;
}) {
  return <details id={evidenceId}>
    <summary>Profit concentration</summary>
    {summary.winnerCount === 0 ? <p>No profitable closed trades.</p> : <>
      <p>{summary.positivePnl}{quoteAsset ? ` ${quoteAsset}` : ""} across {summary.winnerCount.toLocaleString()} winning trades.</p>
      <dl className="workspace-inspector">
        <dt>Largest winner share</dt><dd>{share(metrics.largest_winning_trade_share)}</dd>
        <dt>Top five winners share</dt><dd>{share(metrics.top_five_winning_trades_share)}</dd>
        <dt>Top tenth of winners ({summary.topDecileCount.toLocaleString()})</dt>
        <dd>{share(metrics.top_decile_winning_trades_share)}</dd>
      </dl>
      <table>
        <caption>Largest winning trades</caption>
        <thead><tr><th scope="col">Exit order</th><th scope="col">Closed at (UTC)</th><th scope="col">Net P&L</th></tr></thead>
        <tbody>{summary.largest.map(trade => <tr key={trade.exit_order_id}>
          <th scope="row">{trade.exit_order_id}</th><td>{new Date(trade.exit_ms).toISOString()}</td><td>{trade.net_pnl}</td>
        </tr>)}</tbody>
      </table>
    </>}
  </details>;
}
