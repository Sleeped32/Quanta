"""Causal market regime labels on the pinned candle timeframe."""

from collections import Counter, deque
from dataclasses import asdict, dataclass
from fractions import Fraction

LOOKBACK_RETURNS = 20
TREND_BPS = 100
VOLATILITY_BPS = 100
BPS = 10000


@dataclass(frozen=True, slots=True)
class RegimeSample:
    at_ms: int
    source_open_ms: int
    trend: str
    volatility: str


class MarketRegimes:
    """Classify fresh closes after a contiguous trailing warm-up window."""

    def __init__(self, timeframe_ms: int) -> None:
        self._timeframe = timeframe_ms
        self._returns: deque[Fraction] = deque(maxlen=LOOKBACK_RETURNS)
        self._prices: deque[Fraction] = deque(maxlen=LOOKBACK_RETURNS + 1)
        self.samples: list[RegimeSample] = []

    def observe(self, source_open_ms: int, at_ms: int, close: str) -> None:
        price = Fraction(close)
        if self.samples:
            previous = self.samples[-1]
            source_elapsed = source_open_ms - previous.source_open_ms
            if source_elapsed <= 0:
                return
            if source_elapsed == at_ms - previous.at_ms == self._timeframe:
                self._returns.append(abs(price / self._prices[-1] - 1))
            else:
                self._returns.clear()
                self._prices.clear()
        self._prices.append(price)
        trend = volatility = "unclassified"
        if len(self._returns) == LOOKBACK_RETURNS:
            change = (price / self._prices[0] - 1) * BPS
            trend = "range"
            if change >= TREND_BPS:
                trend = "up"
            elif change <= -TREND_BPS:
                trend = "down"
            absolute_change = sum(self._returns) * BPS
            volatility = "high" if absolute_change >= VOLATILITY_BPS * LOOKBACK_RETURNS else "low"
        self.samples.append(RegimeSample(at_ms, source_open_ms, trend, volatility))

    def payload(self) -> dict:
        return {
            "policy": {
                "version": 1, "lookbackReturns": LOOKBACK_RETURNS,
                "trendThresholdBps": TREND_BPS, "volatilityThresholdBps": VOLATILITY_BPS,
                "timeframeMs": self._timeframe,
            },
            "samples": [asdict(sample) for sample in self.samples],
            "trendCounts": dict(Counter(sample.trend for sample in self.samples)),
            "volatilityCounts": dict(Counter(sample.volatility for sample in self.samples)),
        }
