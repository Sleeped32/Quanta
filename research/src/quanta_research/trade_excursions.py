"""Observed position P&L extrema in the market replay's availability order."""

from dataclasses import asdict, dataclass
from fractions import Fraction


@dataclass(frozen=True, slots=True)
class Excursion:
    """Favourable and adverse quote P&L for one position cycle."""

    entry_order_id: int
    exit_order_id: int | None
    favorable: Fraction
    favorable_ms: int
    adverse: Fraction
    adverse_ms: int
    samples: int


@dataclass(frozen=True, slots=True)
class TradeExcursions:
    """Closed position excursions and the separate live-at-end observation."""

    closed: tuple[Excursion, ...] = ()
    open_position: Excursion | None = None

    @property
    def maximum_favorable(self) -> Fraction | None:
        return max((trade.favorable for trade in self.closed), default=None)

    @property
    def maximum_adverse(self) -> Fraction | None:
        return min((trade.adverse for trade in self.closed), default=None)

    def payload(self) -> dict:
        return {
            "closed": [asdict(trade) for trade in self.closed],
            "open": asdict(self.open_position) if self.open_position else None,
        }


class TradeExcursionTracker:
    """Sample marked equity relative to cash immediately before entering each trade."""

    def __init__(self) -> None:
        self._closed: list[Excursion] = []
        self._entry: tuple[int, int, Fraction] | None = None
        self._favorable = (Fraction(0), 0)
        self._adverse = (Fraction(0), 0)
        self._samples = 0

    def settle(
        self, order_id: int, at_ms: int, cash_before: Fraction, equity: Fraction, *, position_open: bool,
    ) -> None:
        """Capture a settled fill and finish the excursion when inventory reaches zero."""
        if self._entry is None:
            self._entry = (order_id, at_ms, cash_before)
            self._favorable = self._adverse = (Fraction(0), at_ms)
            self._samples = 0
        self._sample(at_ms, equity)
        if not position_open:
            self._closed.append(self._record(order_id))
            self._entry = None

    def observe_close(self, at_ms: int, source_close_ms: int, equity: Fraction) -> None:
        """Use an available close whose source price follows entry."""
        if self._entry is not None and source_close_ms > self._entry[1]:
            self._sample(at_ms, equity)

    def _sample(self, at_ms: int, equity: Fraction) -> None:
        assert self._entry is not None
        pnl = equity - self._entry[2]
        if pnl > self._favorable[0]:
            self._favorable = (pnl, at_ms)
        if pnl < self._adverse[0]:
            self._adverse = (pnl, at_ms)
        self._samples += 1

    def _record(self, exit_order_id: int | None) -> Excursion:
        assert self._entry is not None
        return Excursion(self._entry[0], exit_order_id, *self._favorable, *self._adverse, self._samples)

    def summarize(self) -> TradeExcursions:
        return TradeExcursions(tuple(self._closed), self._record(None) if self._entry is not None else None)
