"""Elapsed time in market and the value of inventory at observed equity marks."""

from dataclasses import dataclass
from decimal import Context, Decimal, ROUND_HALF_EVEN, localcontext
from fractions import Fraction

from quanta_research.trade_statistics import TradeStatistics

EXPOSURE_CONTEXT = Context(prec=48, rounding=ROUND_HALF_EVEN)
DISPLAY_PRECISION = Decimal("0.000000000001")


@dataclass(frozen=True, slots=True)
class Exposure:
    invested_ms: int = 0
    duration_ms: int = 0
    mark_count: int = 0
    mean: Decimal | None = None
    peak: Fraction | None = None

    @property
    def time_in_market(self) -> Fraction | None:
        return Fraction(self.invested_ms, self.duration_ms) if self.duration_ms else None


class ExposureTracker:
    """Accumulate gross long exposure across fresh closing marks."""

    def __init__(self) -> None:
        self._sum = Decimal(0)
        self._count = 0
        self._peak: Fraction | None = None

    def observe(self, equity: Fraction, cash: Fraction) -> None:
        if equity <= 0:
            return
        exposure = (equity - cash) / equity
        self._peak = exposure if self._peak is None else max(self._peak, exposure)
        self._count += 1
        with localcontext(EXPOSURE_CONTEXT):
            self._sum += Decimal(exposure.numerator) / exposure.denominator

    def summarize(self, trades: TradeStatistics, start_ms: int, end_ms: int) -> Exposure:
        invested = sum(trade.duration_ms for trade in trades.closed) + (trades.holding_periods.open_age_ms or 0)
        with localcontext(EXPOSURE_CONTEXT):
            mean = (self._sum / self._count).quantize(DISPLAY_PRECISION) if self._count else None
        return Exposure(invested, end_ms - start_ms, self._count, mean, self._peak)
