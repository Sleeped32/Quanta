"""Availability-gated lookback windows over an immutable dataset version."""

from bisect import bisect_left

from quanta_research.market_parquet import CandleFile
from quanta_research.simulation_clock import CloseEvent, market_events


def replay_version(catalog, key):
    _, path = catalog.resolve(key)
    with CandleFile(path) as source:
        return market_events(source.instrument, source.timeframe_ms, source.candles())


def close_windows(events, lookback):
    """Yield the triggering close and the latest known bars in market-open order."""
    if type(lookback) is not int or not 1 <= lookback <= 512:
        raise ValueError("Lookback must be between 1 and 512 bars.")
    window = []
    prior = -1
    for event in events:
        if event.time_ms < prior:
            raise ValueError("Replay availability moved backwards.")
        prior = event.time_ms
        if not isinstance(event, CloseEvent):
            continue
        opened = event.candle["openTimeMs"]
        index = bisect_left(window, opened, key=lambda item: item.candle["openTimeMs"])
        window.insert(index, event)
        if len(window) > lookback:
            window.pop(0)
        yield event, tuple(window)
