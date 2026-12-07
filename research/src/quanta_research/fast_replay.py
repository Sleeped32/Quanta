"""Dense chronological replay and constant-time rolling mean for eligible spot runs."""

from collections import deque
from decimal import Decimal, localcontext
from pathlib import Path
from types import MappingProxyType

from quanta_research.market_parquet import CandleFile
from quanta_research.simulation_clock import CloseEvent, OpenEvent

MAX_FAST_CANDLES = 100_000


def fast_events(path: Path, check_cancelled) -> tuple[OpenEvent | CloseEvent, ...]:
    """Read verified candles in natural event order, without an event sort or a second validation pass."""
    events = []
    previous_close = None
    with CandleFile(path) as source:
        if source.file.metadata.num_rows > MAX_FAST_CANDLES:
            raise ValueError(f"Fast mode accepts at most {MAX_FAST_CANDLES:,} candles.")
        for candle in source.candles():
            check_cancelled()
            opened = candle["openTimeMs"]
            closed = candle["closeTimeMs"]
            if candle["availableTimeMs"] != closed or (previous_close is not None and opened != previous_close):
                raise ValueError("Fast mode requires contiguous candles available at their scheduled close.")
            events.append(OpenEvent(opened, source.instrument["instrumentId"], source.instrument["venue"], candle["open"]))
            events.append(CloseEvent(closed, MappingProxyType(candle)))
            previous_close = closed
    return tuple(events)


class FastMean:
    """Compute the reference SMA with a rolling sum and its original 34-digit division."""

    def __init__(self, period: int) -> None:
        self._period = period
        self._window: deque[Decimal] = deque()
        self._sum = Decimal(0)

    def observe(self, price: str) -> tuple[Decimal, Decimal | None]:
        close = Decimal(price)
        with localcontext() as context:
            context.prec = 140
            if len(self._window) == self._period:
                self._sum -= self._window.popleft()
            self._window.append(close)
            self._sum += close
            if len(self._window) < self._period:
                return close, None
            context.prec = 34
            return close, self._sum / self._period
