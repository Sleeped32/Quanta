type Ratio = [number, number];

export type Benchmark = {
  equity: string;
  fills?: number;
  fees?: string;
  entryMs?: number | null;
  entryOutcome?: string | null;
  entryReason?: string | null;
};

export type BenchmarkMetrics = {
  final_equity: string;
  net_pnl?: string;
  net_return: Ratio | null;
  max_drawdown: Ratio | null;
  benchmark_net_pnl?: string | null;
  benchmark_net_return?: Ratio | null;
  benchmark_max_drawdown?: Ratio | null;
  excess_net_pnl?: string | null;
  excess_net_return?: Ratio | null;
};

function relative(value: Ratio | null | undefined, unit = "%"): string {
  return value ? `${(100 * value[0] / value[1]).toFixed(2)}${unit}` : "Unavailable";
}

export function BenchmarkComparison({ benchmark, metrics, quoteAsset, strategyFills, strategyFees, evidenceId }: {
  benchmark: Benchmark; metrics: BenchmarkMetrics; quoteAsset?: string | null; strategyFills: number; strategyFees: string; evidenceId?: string;
}) {
  if (metrics.benchmark_net_pnl === undefined) return <p>Buy-and-hold final equity {benchmark.equity}</p>;
  return <details id={evidenceId}>
    <summary>Benchmark comparison</summary>
    <table>
      <caption>{quoteAsset ? `Amounts in ${quoteAsset}` : "Strategy and buy and hold"}</caption>
      <thead><tr><th scope="col">Metric</th><th scope="col">Strategy</th><th scope="col">Buy and hold</th></tr></thead>
      <tbody>
        <tr><th scope="row">Final equity</th><td>{metrics.final_equity}</td><td>{benchmark.equity}</td></tr>
        <tr><th scope="row">Net P&L</th><td>{metrics.net_pnl}</td><td>{metrics.benchmark_net_pnl}</td></tr>
        <tr><th scope="row">Net return</th><td>{relative(metrics.net_return)}</td><td>{relative(metrics.benchmark_net_return)}</td></tr>
        <tr><th scope="row">Maximum drawdown</th><td>{relative(metrics.max_drawdown)}</td><td>{relative(metrics.benchmark_max_drawdown)}</td></tr>
        <tr><th scope="row">Fees</th><td>{strategyFees}</td><td>{benchmark.fees}</td></tr>
        <tr><th scope="row">Fills</th><td>{strategyFills}</td><td>{benchmark.fills}</td></tr>
      </tbody>
    </table>
    <p>Excess P&L {metrics.excess_net_pnl}{quoteAsset ? ` ${quoteAsset}` : ""} · Excess return {relative(metrics.excess_net_return, " pp")}</p>
    {benchmark.entryMs != null
      ? <p>Benchmark entry {new Date(benchmark.entryMs).toISOString()}</p>
      : <p>Benchmark held cash throughout{benchmark.entryReason ? ` · ${benchmark.entryReason.replace(/_/g, " ")}` : ""}</p>}
  </details>;
}
