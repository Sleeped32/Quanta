"""Versioned calculations and definitions shared by research result projections."""

from collections.abc import Callable
from dataclasses import asdict, dataclass
from decimal import Decimal
from fractions import Fraction

from quanta_research.benchmark import Benchmark
from quanta_research.cost_attribution import ExecutionCosts
from quanta_research.exposure import Exposure
from quanta_research.profit_concentration import ProfitConcentration
from quanta_research.return_distribution import ReturnDistribution
from quanta_research.risk_metrics import RiskStatistics
from quanta_research.trade_excursions import TradeExcursions
from quanta_research.trade_statistics import TradeStatistics

METRIC_REGISTRY_VERSION = 13
COMPATIBLE_METRIC_REGISTRIES = (None, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, METRIC_REGISTRY_VERSION)
RISK_ANNUALIZATION = "Scale by the square root of the number of pinned timeframe intervals in 365 days."
RISK_SAMPLING = "Consecutive positive-baseline equity marks with matching source and availability intervals."
MetricValue = Decimal | Fraction | int | tuple[int, int] | None


@dataclass(frozen=True, slots=True)
class MetricInputs:
    """Exact ledger facts used by the initial result metrics."""

    starting_equity: Fraction
    final_equity: Fraction
    fills: int
    fees: Fraction
    max_drawdown: Fraction | None
    realized_pnl: Fraction
    unrealized_pnl: Fraction
    risk: RiskStatistics = RiskStatistics()
    max_drawdown_duration_ms: int | None = None
    distribution: ReturnDistribution = ReturnDistribution()
    trades: TradeStatistics = TradeStatistics()
    excursions: TradeExcursions = TradeExcursions()
    costs: ExecutionCosts = ExecutionCosts()
    exposure: Exposure = Exposure()
    concentration: ProfitConcentration = ProfitConcentration()
    benchmark: Benchmark | None = None


@dataclass(frozen=True, slots=True)
class Metric:
    """One stable metric key, calculation and public definition."""

    key: str
    name: str
    formula: str
    unit: str
    sampling: str
    baseline: str
    compute: Callable[[MetricInputs], MetricValue]
    annualization: str = "Unannualized whole-run value."
    undefined_when: str | None = None

    def metadata(self) -> dict:
        """Return the definition without exposing an implementation callable."""
        definition = asdict(self)
        definition.pop("compute")
        return definition


def _net_return(data: MetricInputs) -> tuple[int, int] | None:
    if not data.starting_equity:
        return None
    return ((data.final_equity - data.starting_equity) / data.starting_equity).as_integer_ratio()


def _ratio(value: Fraction | None) -> tuple[int, int] | None:
    return value.as_integer_ratio() if value is not None else None


def _excess_return(data: MetricInputs) -> tuple[int, int] | None:
    if data.benchmark is None or data.benchmark.net_return is None or not data.starting_equity:
        return None
    return _ratio((data.final_equity - data.starting_equity) / data.starting_equity - data.benchmark.net_return)


CLOSED_SAMPLING = "Settled position cycles from first buy to zero inventory."
HOLDING_BASELINE = "Elapsed time between first buy fill and final sell fill for each closed trade."
EXCURSION_SAMPLING = "Settled fills and fresh, available close marks during completed positions."
EXCURSION_BASELINE = "Cash immediately before entry, when inventory is zero."
METRICS = (
    Metric(
        "final_equity", "Final equity", "Quote cash plus inventory marked at the final available close.",
        "quote_currency", "Last available equity mark. Use starting equity when no marks are available.",
        "Starting equity and the selected run's valuation policy.", lambda data: data.final_equity,
    ),
    Metric(
        "fills", "Fills", "Count completed simulated executions.",
        "count", "Settled fills over the whole run.", "The selected run's simulated order ledger.", lambda data: data.fills,
    ),
    Metric(
        "fees", "Execution fees", "Sum the recorded fees charged on settled fills.",
        "quote_currency", "Settled fills over the whole run.",
        "The selected run's fee policy and recorded fill fees.", lambda data: data.fees,
    ),
    Metric(
        "net_return", "Net return", "(Final equity − starting equity) ÷ starting equity.",
        "ratio", "Starting equity and the last available equity mark.", "Starting equity of the selected run.",
        _net_return, undefined_when="Starting equity is zero.",
    ),
    Metric(
        "max_drawdown", "Maximum drawdown", "Largest (running peak equity − current equity) ÷ running peak equity.",
        "ratio", "Available close equity marks in replay order, following starting equity.",
        "Running peak equity of the selected run.", lambda data: data.max_drawdown.as_integer_ratio()
        if data.max_drawdown is not None else None, undefined_when="Starting equity is zero.",
    ),
    Metric(
        "net_pnl", "Net P&L", "Final equity minus starting equity.",
        "quote_currency", "Starting and final marked equity.", "Starting equity of the selected run.",
        lambda data: data.final_equity - data.starting_equity,
    ),
    Metric(
        "realized_pnl", "Realized P&L", "Cumulative net sale proceeds minus the allocated cost basis of sold inventory.",
        "quote_currency", "All settled sales through the final available mark.",
        "Cost basis includes fees on purchases. Sale proceeds are net of fees.", lambda data: data.realized_pnl,
    ),
    Metric(
        "unrealized_pnl", "Unrealized P&L", "Final marked inventory value minus its remaining cost basis.",
        "quote_currency", "Inventory valued at the final available close.",
        "Remaining basis includes paid acquisition fees.", lambda data: data.unrealized_pnl,
    ),
    Metric(
        "risk_return_count", "Risk return samples", "Count contiguous positive-baseline equity returns.",
        "count", RISK_SAMPLING, "The saved close equity series.", lambda data: data.risk.count,
    ),
    Metric(
        "annualized_volatility", "Annualized volatility", "Sample standard deviation of simple equity returns.",
        "ratio", RISK_SAMPLING, "The selected run's mean simple equity return.",
        lambda data: data.risk.annualized_volatility, annualization=RISK_ANNUALIZATION,
        undefined_when="Fewer than two eligible returns.",
    ),
    Metric(
        "sharpe", "Sharpe ratio", "Mean simple equity return divided by sample standard deviation.",
        "ratio", RISK_SAMPLING, "Zero risk-free return.", lambda data: data.risk.sharpe,
        annualization=RISK_ANNUALIZATION, undefined_when="Fewer than two eligible returns or zero volatility.",
    ),
    Metric(
        "sortino", "Sortino ratio", "Mean simple equity return divided by the root mean square of negative returns.",
        "ratio", RISK_SAMPLING, "Zero minimum acceptable return. The downside mean includes every eligible bar.",
        lambda data: data.risk.sortino, annualization=RISK_ANNUALIZATION,
        undefined_when="Fewer than two eligible returns or zero downside deviation.",
    ),
    Metric(
        "max_drawdown_duration_ms", "Longest drawdown duration", "Maximum elapsed time from a peak to recovery or the final mark.",
        "milliseconds", "Available close equity marks in replay order.",
        "The equity peak at the start of each drawdown.", lambda data: data.max_drawdown_duration_ms,
        undefined_when="No drawdown episodes with a positive starting equity.",
    ),
    Metric(
        "period_return_p25", "25th-percentile bar return", "Inclusive linear 25th percentile of simple returns.",
        "ratio", RISK_SAMPLING, "The selected run's eligible bar returns.",
        lambda data: data.distribution.first_quartile, undefined_when="No eligible returns.",
    ),
    Metric(
        "period_return_median", "Median bar return", "Inclusive linear 50th percentile of simple returns.",
        "ratio", RISK_SAMPLING, "The selected run's eligible bar returns.",
        lambda data: data.distribution.median, undefined_when="No eligible returns.",
    ),
    Metric(
        "period_return_p75", "75th-percentile bar return", "Inclusive linear 75th percentile of simple returns.",
        "ratio", RISK_SAMPLING, "The selected run's eligible bar returns.",
        lambda data: data.distribution.third_quartile, undefined_when="No eligible returns.",
    ),
    Metric(
        "closed_trade_count", "Closed trades", "Count completed spot positions.", "count", CLOSED_SAMPLING,
        "The settled fill ledger.", lambda data: len(data.trades.closed),
    ),
    Metric(
        "trade_win_rate", "Win rate", "Profitable closed trades divided by all closed trades.", "ratio", CLOSED_SAMPLING,
        "Trades with positive realized P&L.", lambda data: _ratio(data.trades.win_rate),
        undefined_when="No closed trades.",
    ),
    Metric(
        "trade_expectancy", "Trade expectancy", "Mean net P&L per closed trade.", "quote_currency", CLOSED_SAMPLING,
        "Net proceeds and allocated purchase cost basis, including execution fees.",
        lambda data: data.trades.expectancy, undefined_when="No closed trades.",
    ),
    Metric(
        "average_trade_win", "Average winning trade", "Mean P&L of profitable closed trades.", "quote_currency",
        CLOSED_SAMPLING, "Profitable trades' realized P&L.", lambda data: data.trades.average_win,
        undefined_when="No profitable closed trades.",
    ),
    Metric(
        "average_trade_loss", "Average losing trade", "Mean P&L of loss-making closed trades.", "quote_currency",
        CLOSED_SAMPLING, "Loss-making trades' realized P&L.", lambda data: data.trades.average_loss,
        undefined_when="No loss-making closed trades.",
    ),
    Metric(
        "profit_factor", "Profit factor", "Total winning P&L divided by the magnitude of total losing P&L.",
        "ratio", CLOSED_SAMPLING, "Closed trade profits and losses after fees.",
        lambda data: _ratio(data.trades.profit_factor), undefined_when="No loss-making closed trades.",
    ),
    Metric(
        "mean_holding_period_ms", "Mean holding period", "Arithmetic mean of completed position durations.",
        "milliseconds", CLOSED_SAMPLING, HOLDING_BASELINE, lambda data: _ratio(data.trades.holding_periods.mean_ms),
        undefined_when="No closed trades.",
    ),
    Metric(
        "median_holding_period_ms", "Median holding period", "Median of completed position durations.",
        "milliseconds", CLOSED_SAMPLING, HOLDING_BASELINE, lambda data: _ratio(data.trades.holding_periods.median_ms),
        undefined_when="No closed trades.",
    ),
    Metric(
        "shortest_holding_period_ms", "Shortest holding period", "Minimum completed position duration.",
        "milliseconds", CLOSED_SAMPLING, HOLDING_BASELINE, lambda data: data.trades.holding_periods.shortest_ms,
        undefined_when="No closed trades.",
    ),
    Metric(
        "longest_holding_period_ms", "Longest holding period", "Maximum completed position duration.",
        "milliseconds", CLOSED_SAMPLING, HOLDING_BASELINE, lambda data: data.trades.holding_periods.longest_ms,
        undefined_when="No closed trades.",
    ),
    Metric(
        "open_position_age_ms", "Open position age", "Final equity mark time minus the first buy fill time.",
        "milliseconds", "Position remaining open at the end of replay.", "First buy fill of the open position.",
        lambda data: data.trades.holding_periods.open_age_ms,
        undefined_when="No open position or no equity mark at or after entry.",
    ),
    Metric(
        "maximum_favorable_excursion", "Maximum favourable excursion",
        "Largest positive equity change from entry cash, floored at zero.",
        "quote_currency", EXCURSION_SAMPLING, EXCURSION_BASELINE,
        lambda data: data.excursions.maximum_favorable, undefined_when="No closed trades.",
    ),
    Metric(
        "maximum_adverse_excursion", "Maximum adverse excursion",
        "Lowest equity change from entry cash, capped at zero.",
        "quote_currency", EXCURSION_SAMPLING, EXCURSION_BASELINE,
        lambda data: data.excursions.maximum_adverse, undefined_when="No closed trades.",
    ),
    Metric(
        "longest_winning_streak", "Longest winning streak", "Maximum consecutive trades with positive net P&L.",
        "count", CLOSED_SAMPLING, "Settled trade order. Flat trades break streaks.",
        lambda data: data.trades.longest_win.count if data.trades.longest_win else 0,
    ),
    Metric(
        "longest_losing_streak", "Longest losing streak", "Maximum consecutive trades with negative net P&L.",
        "count", CLOSED_SAMPLING, "Settled trade order. Flat trades break streaks.",
        lambda data: data.trades.longest_loss.count if data.trades.longest_loss else 0,
    ),
    Metric(
        "buy_execution_fees", "Buy fees", "Sum quote fees charged on settled buys.",
        "quote_currency", "Settled fills over the whole run.", "Recorded fees in the quote asset.",
        lambda data: data.costs.buy_fees,
    ),
    Metric(
        "sell_execution_fees", "Sell fees", "Sum quote fees charged on settled sells.",
        "quote_currency", "Settled fills over the whole run.", "Recorded fees in the quote asset.",
        lambda data: data.costs.sell_fees,
    ),
    Metric(
        "buy_execution_slippage", "Buy slippage", "Sum adverse difference between settled buy gross and reference gross.",
        "quote_currency", "Settled fills over the whole run.", "Same settled quantity valued at the reference open.",
        lambda data: data.costs.buy_slippage,
    ),
    Metric(
        "sell_execution_slippage", "Sell slippage", "Sum adverse difference between reference gross and settled sell gross.",
        "quote_currency", "Settled fills over the whole run.", "Same settled quantity valued at the reference open.",
        lambda data: data.costs.sell_slippage,
    ),
    Metric(
        "execution_slippage", "Total slippage", "Add buy and sell slippage.",
        "quote_currency", "Settled fills over the whole run.", "Same settled quantity valued at the reference open.",
        lambda data: data.costs.slippage,
    ),
    Metric(
        "total_execution_cost", "Total execution cost", "Add settled fees and measured slippage.",
        "quote_currency", "Settled fills over the whole run.", "Recorded fees and same-quantity reference-open cost.",
        lambda data: data.costs.total,
    ),
    Metric(
        "invested_duration_ms", "Invested duration", "Total elapsed milliseconds holding positive inventory.",
        "milliseconds", "Fill intervals through the final equity mark.",
        "Settled position inventory.", lambda data: data.exposure.invested_ms,
    ),
    Metric(
        "exposure_duration_ms", "Observation duration", "Final equity mark time minus the first replay event time.",
        "milliseconds", "First market event through the final equity mark.",
        "The pinned replay window.", lambda data: data.exposure.duration_ms,
    ),
    Metric(
        "time_in_market", "Time in market", "Invested duration divided by observation duration.",
        "ratio", "Fill intervals through the final equity mark.",
        "The pinned replay window.", lambda data: _ratio(data.exposure.time_in_market),
        undefined_when="No elapsed observation time.",
    ),
    Metric(
        "mean_gross_exposure", "Mean gross exposure", "Arithmetic mean of marked inventory value divided by equity.",
        "ratio", "Fresh available close marks with positive total equity.",
        "Each mark's total equity.", lambda data: data.exposure.mean,
        undefined_when="No eligible equity marks.",
    ),
    Metric(
        "peak_gross_exposure", "Peak gross exposure", "Maximum marked inventory value divided by equity.",
        "ratio", "Fresh available close marks with positive total equity.",
        "Each mark's total equity.", lambda data: _ratio(data.exposure.peak),
        undefined_when="No eligible equity marks.",
    ),
    Metric(
        "exposure_mark_count", "Exposure samples", "Count fresh available close marks with positive total equity.",
        "count", "Fresh available close marks with positive total equity.",
        "The saved replay's closing valuations.", lambda data: data.exposure.mark_count,
    ),
    Metric(
        "largest_winning_trade_share", "Largest winner share", "Largest closed trade profit divided by positive trade P&L.",
        "ratio", CLOSED_SAMPLING, "Sum of profitable closed trades' P&L after fees.",
        lambda data: _ratio(data.concentration.largest_share), undefined_when="No winning trades.",
    ),
    Metric(
        "top_five_winning_trades_share", "Top five winners share", "Sum of up to five largest closed trade profits divided by positive trade P&L.",
        "ratio", CLOSED_SAMPLING, "Sum of profitable closed trades' P&L after fees.",
        lambda data: _ratio(data.concentration.top_five_share), undefined_when="No winning trades.",
    ),
    Metric(
        "top_decile_winning_trades_share", "Top tenth of winners share",
        "Sum of profits from the top tenth of winning trades, rounding the trade count up, divided by positive trade P&L.",
        "ratio", CLOSED_SAMPLING, "Sum of profitable closed trades' P&L after fees.",
        lambda data: _ratio(data.concentration.top_decile_share), undefined_when="No winning trades.",
    ),
    Metric(
        "benchmark_net_pnl", "Benchmark net P&L", "Benchmark final equity minus starting equity.",
        "quote_currency", "Final available mark.", "Independent next-open buy and hold.",
        lambda data: data.benchmark.net_pnl if data.benchmark is not None else None,
    ),
    Metric(
        "benchmark_net_return", "Benchmark net return", "Benchmark net P&L divided by starting equity.",
        "ratio", "Final available mark.", "Independent next-open buy and hold.",
        lambda data: _ratio(data.benchmark.net_return) if data.benchmark is not None else None,
        undefined_when="Starting equity is zero or the benchmark is unavailable.",
    ),
    Metric(
        "benchmark_max_drawdown", "Benchmark maximum drawdown", "Largest fractional decline from the benchmark's running peak.",
        "ratio", "Available closing valuations on the strategy's replay clock.", "Independent next-open buy and hold.",
        lambda data: _ratio(data.benchmark.drawdown) if data.benchmark is not None else None,
        undefined_when="Starting equity is zero or the benchmark is unavailable.",
    ),
    Metric(
        "excess_net_pnl", "Excess net P&L", "Strategy final equity minus benchmark final equity.",
        "quote_currency", "Final available mark.", "Independent next-open buy and hold.",
        lambda data: data.final_equity - data.benchmark.equity if data.benchmark is not None else None,
    ),
    Metric(
        "excess_net_return", "Excess net return", "Strategy net return minus benchmark net return.",
        "ratio", "Final available mark.", "Independent next-open buy and hold.",
        _excess_return, undefined_when="Starting equity is zero or the benchmark is unavailable.",
    ),
)


def metric_catalog() -> tuple[dict, ...]:
    """Discover the initial result metrics and their calculation definitions."""
    return tuple(metric.metadata() for metric in METRICS)


def calculate_metrics(inputs: MetricInputs) -> dict[str, MetricValue]:
    """Calculate exact metric values from the same verified experiment ledger."""
    return {metric.key: metric.compute(inputs) for metric in METRICS}
