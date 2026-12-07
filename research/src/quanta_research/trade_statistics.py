"""Completed spot position cycles and statistics from the settled fill ledger."""

from collections.abc import Iterable
from dataclasses import asdict, dataclass
from decimal import Decimal, ROUND_HALF_EVEN, localcontext
from fractions import Fraction
from itertools import groupby
from statistics import median

from quanta_research.spot_execution import Fill

AVERAGE_PRECISION = Decimal("0.000000000001")


@dataclass(frozen=True, slots=True)
class ClosedTrade:
    """One position from the first purchase until inventory returns to zero."""

    entry_ms: int
    exit_ms: int
    order_ids: tuple[int, ...]
    net_pnl: Fraction

    @property
    def duration_ms(self) -> int:
        return self.exit_ms - self.entry_ms


def _average(amount: Fraction, count: int) -> Decimal | None:
    if count == 0:
        return None
    with localcontext() as context:
        context.prec = 80
        context.rounding = ROUND_HALF_EVEN
        mean = amount / count
        return (Decimal(mean.numerator) / mean.denominator).quantize(AVERAGE_PRECISION)


@dataclass(frozen=True, slots=True)
class HoldingPeriods:
    """Elapsed time for completed positions and the last observed open position."""

    mean_ms: Fraction | None = None
    median_ms: Fraction | None = None
    shortest_ms: int | None = None
    longest_ms: int | None = None
    open_age_ms: int | None = None


@dataclass(frozen=True, slots=True)
class TradeStreak:
    """A sequence of consecutive closed trades with the same signed outcome."""

    outcome: str
    count: int
    first_exit_order_id: int
    last_exit_order_id: int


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
    holding_periods: HoldingPeriods = HoldingPeriods()
    longest_win: TradeStreak | None = None
    longest_loss: TradeStreak | None = None
    latest_streak: TradeStreak | None = None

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
            "closed": [{**asdict(trade), "duration_ms": trade.duration_ms} for trade in self.closed],
            "wins": self.wins,
            "losses": self.losses,
            "flat": self.flat,
            "open_position": self.open_position,
        }

    def streak_payload(self) -> dict:
        return {
            key: asdict(streak) if streak is not None else None
            for key, streak in (("longestWin", self.longest_win), ("longestLoss", self.longest_loss),
                                ("latest", self.latest_streak))
        }


def _outcome(trade: ClosedTrade) -> str:
    if trade.net_pnl == 0:
        return "flat"
    return "win" if trade.net_pnl > 0 else "loss"


def _streaks(closed: list[ClosedTrade]) -> tuple[TradeStreak | None, TradeStreak | None, TradeStreak | None]:
    longest: dict[str, TradeStreak] = {}
    latest = None
    for outcome, group in groupby(closed, _outcome):
        if outcome == "flat":
            latest = None
            continue
        first_id = last_id = next(group).order_ids[-1]
        count = 1
        for trade in group:
            last_id = trade.order_ids[-1]
            count += 1
        latest = TradeStreak(outcome, count, first_id, last_id)
        previous = longest.get(outcome)
        if previous is None or count > previous.count:
            longest[outcome] = latest
    return longest.get("win"), longest.get("loss"), latest


def analyze_trades(fills: Iterable[Fill], final_mark_ms: int | None = None) -> TradeStatistics:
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
    durations = [trade.duration_ms for trade in closed]
    open_age = final_mark_ms - entry_ms if (
        entry_ms is not None and final_mark_ms is not None and final_mark_ms >= entry_ms
    ) else None
    holding_periods = HoldingPeriods(
        mean_ms=Fraction(sum(durations), len(durations)) if durations else None,
        median_ms=median(map(Fraction, durations)) if durations else None,
        shortest_ms=min(durations, default=None),
        longest_ms=max(durations, default=None),
        open_age_ms=open_age,
    )
    return TradeStatistics(
        tuple(closed), len(wins), len(losses), len(closed) - len(wins) - len(losses),
        sum(wins, Fraction(0)), sum(losses, Fraction(0)), inventory > 0, holding_periods, *_streaks(closed),
    )
