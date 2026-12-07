"""Provider boundary for bounded reads of completed historical spot candles."""

from collections.abc import Iterable
from dataclasses import dataclass
from typing import Protocol

from quanta_research.market_data import (
    Candle, Instrument, market_identifier, parse_market_record, validate_candle_for_instrument,
)


def _integer(value: int, minimum: int) -> None:
    if type(value) is not int or not minimum <= value <= 9_007_199_254_740_991:
        raise ValueError("Expected a safe integer in the supported range.")


@dataclass(frozen=True, slots=True)
class Capabilities:
    """Timeframes in milliseconds and maximum candle count for one adapter read."""

    provider: str
    timeframes_ms: tuple[int, ...]
    max_candles: int

    def __post_init__(self) -> None:
        market_identifier(self.provider)
        _integer(self.max_candles, 1)
        if not isinstance(self.timeframes_ms, tuple) or not self.timeframes_ms:
            raise ValueError("Expected a nonempty tuple of supported timeframes.")
        for timeframe in self.timeframes_ms:
            _integer(timeframe, 1)


@dataclass(frozen=True, slots=True)
class HistoryRequest:
    """Read fully contained candles in [start_ms, end_ms) known by as_of_ms."""

    venue: str
    instrument_id: str
    timeframe_ms: int
    start_ms: int
    end_ms: int
    as_of_ms: int


class HistoricalProvider(Protocol):
    """Adapter methods return decoded v1 records for validation by read_history."""

    @property
    def capabilities(self) -> Capabilities: ...

    def instrument(self, venue: str, instrument_id: str) -> object:
        """Resolve metadata for one instrument, returning None if unavailable."""
        ...

    def candles(self, request: HistoryRequest) -> Iterable[object]:
        """Yield candidate v1 candles for a single bounded request."""
        ...


@dataclass(frozen=True, slots=True)
class HistoryResult:
    instrument: Instrument
    candles: tuple[Candle, ...]


def read_history(provider: HistoricalProvider, request: HistoryRequest) -> HistoryResult:
    """Validate one adapter response atomically, preserving the adapter's row order."""
    caps = provider.capabilities
    market_identifier(request.venue)
    market_identifier(request.instrument_id)
    _integer(request.timeframe_ms, 1)
    for timestamp in (request.start_ms, request.end_ms, request.as_of_ms):
        _integer(timestamp, 0)
    if request.timeframe_ms not in caps.timeframes_ms:
        raise ValueError("Unsupported provider timeframe.")
    span = request.end_ms - request.start_ms
    if not 0 < span <= caps.max_candles * request.timeframe_ms:
        raise ValueError("Requested interval is empty or exceeds the provider limit.")

    metadata = provider.instrument(request.venue, request.instrument_id)
    if metadata is None:
        raise ValueError("Instrument unavailable from provider.")
    instrument = parse_market_record(metadata)
    if (instrument["kind"] != "instrument" or instrument["venue"] != request.venue
            or instrument["instrumentId"] != request.instrument_id):
        raise ValueError("Provider returned metadata for a different instrument.")

    rows: list[Candle] = []
    for record in provider.candles(request):
        if len(rows) >= caps.max_candles:
            raise ValueError("Adapter exceeded the response limit.")
        candle = parse_market_record(record)
        if candle["kind"] != "candle":
            raise ValueError("Expected a v1 candle from the provider.")
        validate_candle_for_instrument(candle, instrument)
        if candle["provider"] != caps.provider or candle["timeframeMs"] != request.timeframe_ms:
            raise ValueError("Candle provider or timeframe differs from the request.")
        if candle["openTimeMs"] < request.start_ms or candle["closeTimeMs"] > request.end_ms:
            raise ValueError("Candle falls outside the requested interval.")
        available = candle["availableTimeMs"]
        if not candle["complete"] or available is None or available > request.as_of_ms:
            raise ValueError("Candle unavailable at the requested cutoff.")
        rows.append(candle)
    return HistoryResult(instrument, tuple(rows))
