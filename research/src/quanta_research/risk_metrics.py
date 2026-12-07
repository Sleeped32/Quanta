"""Risk statistics over consecutive and available equity marks."""

from collections.abc import Iterable, Iterator, Mapping
from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_EVEN, localcontext

YEAR_MS = 365 * 24 * 60 * 60 * 1000
RISK_PRECISION = Decimal("0.000000000001")


@dataclass(frozen=True, slots=True)
class RiskStatistics:
    """Sample count and annualized measures under a zero risk-free baseline."""

    count: int = 0
    annualized_volatility: Decimal | None = None
    sharpe: Decimal | None = None
    sortino: Decimal | None = None


def contiguous_mark_pairs(marks: Iterable[Mapping], timeframe_ms: int) -> Iterator[tuple[Mapping, Mapping]]:
    """Yield consecutive marks with matching source and availability intervals."""
    if type(timeframe_ms) is not int or timeframe_ms <= 0:
        raise ValueError("Invalid return sampling interval.")
    previous = None
    for mark in marks:
        if previous is not None:
            elapsed_source = mark["source_open_ms"] - previous["source_open_ms"]
            if elapsed_source <= 0:
                continue
            elapsed_availability = mark["at_ms"] - previous["at_ms"]
            if elapsed_source == elapsed_availability == timeframe_ms:
                yield previous, mark
        previous = mark


def period_returns(marks: Iterable[Mapping], timeframe_ms: int) -> Iterator[Decimal]:
    """Yield simple returns over eligible equity baselines."""
    for previous, mark in contiguous_mark_pairs(marks, timeframe_ms):
        before = Decimal(previous["equity"])
        if before > 0:
            yield Decimal(mark["equity"]) / before - 1


def risk_statistics(marks: Iterable[Mapping], timeframe_ms: int) -> RiskStatistics:
    """Compute sample volatility, Sharpe and Sortino at the pinned bar periodicity."""
    mean = squared_changes = downside = Decimal(0)
    count = 0
    with localcontext() as context:
        context.prec = 80
        context.rounding = ROUND_HALF_EVEN
        for value in period_returns(marks, timeframe_ms):
            count += 1
            shift = value - mean
            mean += shift / count
            squared_changes += shift * (value - mean)
            if value < 0:
                downside += value * value
        if count < 2:
            return RiskStatistics(count)
        scale = (Decimal(YEAR_MS) / timeframe_ms).sqrt()
        deviation = (max(squared_changes, Decimal(0)) / (count - 1)).sqrt()
        downside_deviation = (downside / count).sqrt()
        return RiskStatistics(
            count,
            (deviation * scale).quantize(RISK_PRECISION),
            (mean / deviation * scale).quantize(RISK_PRECISION) if deviation else None,
            (mean / downside_deviation * scale).quantize(RISK_PRECISION) if downside_deviation else None,
        )
