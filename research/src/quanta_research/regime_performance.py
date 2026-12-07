"""Group eligible equity changes and completed trades by known market regime."""

from bisect import bisect_right
from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_EVEN, localcontext
from fractions import Fraction

from quanta_research.market_regimes import RegimeSample
from quanta_research.risk_metrics import RISK_PRECISION, contiguous_mark_pairs
from quanta_research.trade_statistics import ClosedTrade

UNKNOWN = ("unclassified", "unclassified")


@dataclass(slots=True)
class _Performance:
    bars: int = 0
    bar_pnl: Decimal = Decimal(0)
    sum_of_returns: Decimal = Decimal(0)
    closed_trades: int = 0
    closed_trade_pnl: Fraction = Fraction(0)


def analyze_regime_performance(
    marks: Iterable[Mapping], samples: Sequence[RegimeSample], trades: Iterable[ClosedTrade], timeframe_ms: int,
) -> dict:
    """Assign returns at their starting mark and closed trades at their first fill."""
    timestamps = [sample.at_ms for sample in samples]

    def known_regime(at_ms: int) -> tuple[str, str]:
        index = bisect_right(timestamps, at_ms) - 1
        if index < 0:
            return UNKNOWN
        sample = samples[index]
        return sample.trend, sample.volatility

    grouped: defaultdict[tuple[str, str], _Performance] = defaultdict(_Performance)
    with localcontext() as context:
        context.prec = 80
        context.rounding = ROUND_HALF_EVEN
        for previous, mark in contiguous_mark_pairs(marks, timeframe_ms):
            before = Decimal(previous["equity"])
            if before <= 0:
                continue
            change = Decimal(mark["equity"]) - before
            group = grouped[known_regime(previous["at_ms"])]
            group.bars += 1
            group.bar_pnl += change
            group.sum_of_returns += change / before
        for trade in trades:
            group = grouped[known_regime(trade.entry_ms)]
            group.closed_trades += 1
            group.closed_trade_pnl += trade.net_pnl
        return {"version": 1, "rows": [
            {"trend": trend, "volatility": volatility, "bars": group.bars, "bar_pnl": group.bar_pnl,
             "mean_bar_return": (group.sum_of_returns / group.bars).quantize(RISK_PRECISION) if group.bars else None,
             "closed_trades": group.closed_trades, "closed_trade_pnl": group.closed_trade_pnl}
            for (trend, volatility), group in sorted(grouped.items())
        ]}
