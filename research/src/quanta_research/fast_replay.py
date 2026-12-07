"""Dense chronological replay and constant-time rolling mean for eligible spot runs."""

from collections import deque
from decimal import Decimal, localcontext
from fractions import Fraction
from pathlib import Path
from types import MappingProxyType

from quanta_research.market_parquet import CandleFile
from quanta_research.simulation_clock import CloseEvent, OpenEvent
from quanta_research.structured_strategy import ATOMS, CANDLE_PRICES, Plan

MAX_FAST_CANDLES = 100_000


class FastUnsupported(ValueError):
    """One concrete reason a configuration requires another engine."""

    def __init__(self, reason: str, message: str) -> None:
        super().__init__(message)
        self.reason = reason


def fast_price_fields(strategy: str, plan: Plan | None = None) -> frozenset[str]:
    if strategy == "programmatic":
        raise FastUnsupported("python_strategy", "Fast mode does not run Python strategies.")
    if plan is None:
        return frozenset()
    if any(node.component is not None for node in plan.nodes):
        raise FastUnsupported("python_component", "Fast mode does not run Python components.")
    return frozenset({"close"} | (CANDLE_PRICES & {node.op for node in plan.nodes}))


def dense_candles(source: CandleFile, check_cancelled, price_fields: frozenset[str]):
    """Apply the same eligibility check for preflight and execution."""
    if source.file.metadata.num_rows > MAX_FAST_CANDLES:
        raise FastUnsupported("row_limit", f"Fast mode accepts at most {MAX_FAST_CANDLES:,} candles.")
    if price_fields and source.timeframe_ms != 60000:
        raise FastUnsupported("structured_timeframe", "Structured v1 requires one-minute candles.")
    previous_close = None
    for candle in source.candles():
        check_cancelled()
        opened = candle["openTimeMs"]
        closed = candle["closeTimeMs"]
        if candle["availableTimeMs"] != closed:
            raise FastUnsupported("delayed_close", "Fast mode requires availability at the scheduled close.")
        if previous_close is not None and opened != previous_close:
            raise FastUnsupported("market_gap", "Fast mode requires contiguous candles.")
        if any((Fraction(candle[field]) * ATOMS).denominator != 1 for field in price_fields):
            raise FastUnsupported("structured_precision", "Structured v1 requires prices at eight-decimal precision.")
        previous_close = closed
        yield candle


def fast_events(path: Path, check_cancelled, price_fields: frozenset[str]) -> tuple[OpenEvent | CloseEvent, ...]:
    """Read verified candles in natural event order without sorting."""
    events = []
    with CandleFile(path) as source:
        for candle in dense_candles(source, check_cancelled, price_fields):
            events.append(OpenEvent(candle["openTimeMs"], source.instrument["instrumentId"],
                                    source.instrument["venue"], candle["open"]))
            events.append(CloseEvent(candle["closeTimeMs"], MappingProxyType(candle)))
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
