"""Completed spot position cycles and statistics from the settled fill ledger."""

from collections.abc import Iterable
from dataclasses import asdict, dataclass
from decimal import Decimal, ROUND_HALF_EVEN, localcontext
from fractions import Fraction

from quanta_research.spot_execution import Fill

AVERAGE_PRECISION = Decimal("0.000000000001")


@dataclass(frozen=True, slots=True)
class ClosedTrade:
    """One position from the first purchase until inventory returns to zero."""

    entry_ms: int
    exit_ms: int
    order_ids: tuple[int, ...]
    net_pnl: Fraction


def _average(amount: Fraction, count: int) -> Decimal | None:
    if count == 0:
        return None
    with localcontext() as context:
        context.prec = 80
        context.rounding = ROUND_HALF_EVEN
        mean = amount / count
        return (Decimal(mean.numerator) / mean.denominator).quantize(AVERAGE_PRECISION)


@dataclass(frozen=True, slots=True)
class TradeStatistics:
    """Completed position outcomes, plus whether a later position remains open."""

    closed: tuple[ClosedTrade, ...] = ()
    wins: int = 0
    losses: int = 0
    flat: int = 0
    total_wins: Fraction = Fraction(0)
    total_losses: Fraction = Fraction(0)
    open_position: bool = False

    @property
    def win_rate(self) -> Fraction | None:
        return Fraction(self.wins, len(self.closed)) if self.closed else None

    @property
    def profit_factor(self) -> Fraction | None:
        return self.total_wins / -self.total_losses if self.total_losses else None

    @property
    def expectancy(self) -> Decimal | None:
        return _average(self.total_wins + self.total_losses, len(self.closed))

    @property
    def average_win(self) -> Decimal | None:
        return _average(self.total_wins, self.wins)

    @property
    def average_loss(self) -> Decimal | None:
        return _average(self.total_losses, self.losses)

    def payload(self) -> dict:
        """Serialize the trade references and their classification."""
        return {
            "closed": [asdict(trade) for trade in self.closed],
            "wins": self.wins,
            "losses": self.losses,
            "flat": self.flat,
            "open_position": self.open_position,
        }


def analyze_trades(fills: Iterable[Fill]) -> TradeStatistics:
    """Group settled orders into flat-to-flat cycles and sum realized P&L."""
    inventory = Fraction(0)
    net = Fraction(0)
    entry_ms = None
    order_ids = []
    closed = []
    for fill in fills:
        if fill.quantity <= 0:
            raise ValueError("A settled fill must have positive quantity.")
        if fill.side == "buy":
            if inventory == 0:
                entry_ms = fill.at_ms
            inventory += fill.quantity
        elif fill.side == "sell" and entry_ms is not None and fill.quantity <= inventory:
            inventory -= fill.quantity
            net += fill.realized
        else:
            raise ValueError("Invalid fill sequence for a long-only spot ledger.")
        order_ids.append(fill.order_id)
        if inventory == 0:
            closed.append(ClosedTrade(entry_ms, fill.at_ms, tuple(order_ids), net))
            net = Fraction(0)
            entry_ms = None
            order_ids.clear()
    wins = [trade.net_pnl for trade in closed if trade.net_pnl > 0]
    losses = [trade.net_pnl for trade in closed if trade.net_pnl < 0]
    return TradeStatistics(
        tuple(closed), len(wins), len(losses), len(closed) - len(wins) - len(losses),
        sum(wins, Fraction(0)), sum(losses, Fraction(0)), inventory > 0,
    )
