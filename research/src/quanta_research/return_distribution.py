"""Deterministic distributions of consecutive historical equity returns."""

from bisect import bisect_left, bisect_right
from collections.abc import Iterable, Mapping
from dataclasses import asdict, dataclass
from decimal import Decimal, ROUND_HALF_EVEN, localcontext

from quanta_research.risk_metrics import period_returns

HISTOGRAM_BINS = 12


@dataclass(frozen=True, slots=True)
class ReturnBin:
    """One lower-inclusive interval and its observed count."""

    lower: Decimal
    upper: Decimal
    count: int
    upper_inclusive: bool


@dataclass(frozen=True, slots=True)
class ReturnDistribution:
    """A compact persisted distribution over the eligible return samples."""

    count: int = 0
    negative: int = 0
    zero: int = 0
    positive: int = 0
    minimum: Decimal | None = None
    first_quartile: Decimal | None = None
    median: Decimal | None = None
    third_quartile: Decimal | None = None
    maximum: Decimal | None = None
    bins: tuple[ReturnBin, ...] = ()

    def payload(self) -> dict:
        """Return the data projection for a saved result."""
        data = asdict(self)
        data["bins"] = list(data["bins"])
        return data


def _quartile(values: list[Decimal], numerator: int) -> Decimal:
    rank = Decimal((len(values) - 1) * numerator) / 4
    lower = int(rank)
    upper = min(lower + 1, len(values) - 1)
    return values[lower] + (values[upper] - values[lower]) * (rank - lower)


def _histogram(values: list[Decimal]) -> tuple[ReturnBin, ...]:
    lower, upper = values[0], values[-1]
    if lower == upper:
        return (ReturnBin(lower, upper, len(values), True),)
    span = upper - lower
    edges = {lower + span * position / HISTOGRAM_BINS for position in range(1, HISTOGRAM_BINS)}
    boundaries = sorted(edge for edge in edges if lower < edge < upper)
    counts = [0] * (len(boundaries) + 1)
    for value in values:
        counts[bisect_right(boundaries, value)] += 1
    edges = [lower, *boundaries, upper]
    return tuple(ReturnBin(edges[i], edges[i + 1], count, i == len(counts) - 1)
                 for i, count in enumerate(counts))


def analyze_returns(marks: Iterable[Mapping], timeframe_ms: int) -> ReturnDistribution:
    """Calculate inclusive quartiles and histogram bins over the risk sampling contract."""
    with localcontext() as context:
        context.prec = 80
        context.rounding = ROUND_HALF_EVEN
        values = sorted(period_returns(marks, timeframe_ms))
        if not values:
            return ReturnDistribution()
        negative = bisect_left(values, Decimal(0))
        zero = bisect_right(values, Decimal(0)) - negative
        return ReturnDistribution(
            len(values), negative, zero, len(values) - negative - zero,
            values[0], _quartile(values, 1), _quartile(values, 2), _quartile(values, 3), values[-1],
            _histogram(values),
        )
