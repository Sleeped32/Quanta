"""Concentration of positive closed-trade P&L in the largest winners."""

from dataclasses import asdict, dataclass
from fractions import Fraction
from heapq import nlargest

from quanta_research.trade_statistics import TradeStatistics

TOP_WINNERS = 5


@dataclass(frozen=True, slots=True)
class RankedWin:
    exit_order_id: int
    exit_ms: int
    net_pnl: Fraction


@dataclass(frozen=True, slots=True)
class ProfitConcentration:
    winner_count: int = 0
    positive_pnl: Fraction = Fraction(0)
    top_decile_count: int = 0
    largest_share: Fraction | None = None
    top_five_share: Fraction | None = None
    top_decile_share: Fraction | None = None
    largest: tuple[RankedWin, ...] = ()

    def payload(self) -> dict:
        return {
            "winnerCount": self.winner_count, "positivePnl": self.positive_pnl,
            "topDecileCount": self.top_decile_count, "largest": [asdict(win) for win in self.largest],
        }


def analyze_concentration(trades: TradeStatistics) -> ProfitConcentration:
    """Rank positive net closed trades, preserving settlement order on ties."""
    if not trades.wins:
        return ProfitConcentration()
    decile_count = (trades.wins + 9) // 10
    leaders = nlargest(max(TOP_WINNERS, decile_count),
                       (trade for trade in trades.closed if trade.net_pnl > 0),
                       key=lambda trade: trade.net_pnl)
    top_five = leaders[:TOP_WINNERS]
    total = trades.total_wins
    return ProfitConcentration(
        trades.wins, total, decile_count, leaders[0].net_pnl / total,
        sum(trade.net_pnl for trade in top_five) / total,
        sum(trade.net_pnl for trade in leaders[:decile_count]) / total,
        tuple(RankedWin(trade.order_ids[-1], trade.exit_ms, trade.net_pnl) for trade in top_five),
    )
