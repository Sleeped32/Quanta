"""Availability-gated lookback windows over an immutable dataset version."""

from bisect import bisect_left

from quanta_research.market_parquet import CandleFile
from quanta_research.simulation_clock import CloseEvent, market_events


def replay_version(catalog, key):
    _, path = catalog.resolve(key)
    return replay_path(path)


def replay_path(path):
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


def indicator_at_close(trigger, history, period):
    """Return the indicator for the triggering bar when its contiguous inputs are known."""
    from quanta_research.indicators import rolling_prices

    if type(period) is not int or not 1 <= period <= 500:
        raise ValueError("Invalid indicator warm-up period.")
    opened = trigger.candle["openTimeMs"]
    required = [e for e in history if e.candle["openTimeMs"] <= opened][-period:]
    if not required or required[-1] != trigger:
        return None
    if any(e.time_ms > trigger.time_ms for e in required):
        raise ValueError("Indicator input was unavailable at the trigger.")
    values = rolling_prices((e.candle for e in required), trigger.candle["timeframeMs"], period)
    return list(values)[-1]
