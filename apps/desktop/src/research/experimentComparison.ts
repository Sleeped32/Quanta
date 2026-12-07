import type { BenchmarkMetrics } from "./BenchmarkComparison";
import type { CostMetrics } from "./CostAttributionDetails";
import type { TradeMetrics } from "./TradeStatisticsDetails";

export type SavedComparisonResult = {
  id: string;
  engine?: string | null;
  config: {
    dataset_id: string; initial_cash: string; strategy?: string; strategy_revision_id?: string;
    fee_bps?: number; slippage_bps?: number;
  };
  metricRegistryVersion?: number | null;
  quoteAsset?: string | null;
  metrics: BenchmarkMetrics & CostMetrics & TradeMetrics;
  fillCount: number;
};

type ComparisonConditions = Pick<SavedComparisonResult, "config" | "quoteAsset" | "metricRegistryVersion" | "engine">;

export function normaliseResultId(value: string): string | undefined {
  const id = value.trim().toLowerCase();
  return /^[0-9a-f]{64}$/.test(id) ? id : undefined;
}

function normaliseCash(value: string): string {
  return value.includes(".") ? value.replace(/0+$/, "").replace(/\.$/, "") : value;
}

const conditions: [string, (run: ComparisonConditions) => string | number | null | undefined][] = [
  ["Dataset", run => run.config.dataset_id],
  ["Quote asset", run => run.quoteAsset ?? null],
  ["Starting cash", run => normaliseCash(run.config.initial_cash)],
  ["Execution fees", run => run.config.fee_bps],
  ["Slippage", run => run.config.slippage_bps],
  ["Engine", run => run.engine ?? null],
  ["Metric registry", run => run.metricRegistryVersion ?? null],
];

export function comparisonDifferences(runs: ComparisonConditions[]): string[] {
  return conditions.filter(([, read]) => new Set(runs.map(read)).size > 1).map(([name]) => name);
}
