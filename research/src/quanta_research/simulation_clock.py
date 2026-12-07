"""Immutable public-market observations ordered by modeled availability."""

from dataclasses import dataclass
from types import MappingProxyType
from collections.abc import Iterable, Mapping

from quanta_research.market_data import parse_market_record, validate_candle_for_instrument


@dataclass(frozen=True, slots=True)
class OpenEvent:
    time_ms: int
    instrument_id: str
    venue: str
    price: str


@dataclass(frozen=True, slots=True)
class CloseEvent:
    time_ms: int
    candle: Mapping


def market_events(metadata: object, timeframe_ms: int, records: Iterable[object]):
    """Create a deterministic single-instrument replay from completed canonical history."""
    instrument = parse_market_record(metadata)
    if instrument["kind"] != "instrument" or type(timeframe_ms) is not int or timeframe_ms <= 0:
        raise ValueError("Invalid series context.")
    events = []
    previous = -1
    for raw in records:
        row = parse_market_record(raw)
        if row["kind"] != "candle" or row["timeframeMs"] != timeframe_ms or not row["complete"]:
            raise ValueError("Expected completed candles at the replay timeframe.")
        validate_candle_for_instrument(row, instrument)
        opened = row["openTimeMs"]
        if opened <= previous:
            raise ValueError("Expected strictly increasing opens.")
        previous = opened
        events.append(OpenEvent(opened, row["instrumentId"], row["venue"], row["open"]))
        events.append(CloseEvent(row["availableTimeMs"], MappingProxyType(row)))
    # Stable sort preserves input open order when multiple closes arrive together.
    return tuple(sorted(events, key=lambda event: (event.time_ms, isinstance(event, OpenEvent))))
