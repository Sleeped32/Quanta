"""Versioned calculations and definitions shared by research result projections."""

from collections.abc import Callable
from dataclasses import asdict, dataclass
from fractions import Fraction

METRIC_REGISTRY_VERSION = 2
COMPATIBLE_METRIC_REGISTRIES = (None, 1, METRIC_REGISTRY_VERSION)
MetricValue = Fraction | int | tuple[int, int] | None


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
)


def metric_catalog() -> tuple[dict, ...]:
    """Discover the initial result metrics and their calculation definitions."""
    return tuple(metric.metadata() for metric in METRICS)


def calculate_metrics(inputs: MetricInputs) -> dict[str, MetricValue]:
    """Calculate exact metric values from the same verified experiment ledger."""
    return {metric.key: metric.compute(inputs) for metric in METRICS}
