"""Acquire bounded UTC pages and publish only a complete download."""

from dataclasses import asdict, replace

from quanta_research.market_catalog import DatasetCatalog
from quanta_research.market_normalize import normalize_history
from quanta_research.market_provider import HistoricalProvider, HistoryRequest, read_history

_MAX_ROWS = 250_000


def download_history(catalog: DatasetCatalog, provider: HistoricalProvider, request: HistoryRequest,
                     *, check_cancelled=lambda: None) -> str:
    tf = request.timeframe_ms
    if tf not in provider.capabilities.timeframes_ms or type(tf) is not int:
        raise ValueError("Unsupported timeframe.")
    for timestamp in (request.start_ms, request.end_ms, request.as_of_ms):
        if type(timestamp) is not int or not 0 <= timestamp <= 9_007_199_254_740_991:
            raise ValueError("Invalid request timestamp.")
    if not 0 < request.end_ms - request.start_ms <= _MAX_ROWS * tf:
        raise ValueError("Download interval is empty or exceeds the in-memory row budget.")

    cursor = request.start_ms
    stop = max(cursor, min(request.end_ms, request.as_of_ms))
    page_span = provider.capabilities.max_candles * tf
    rows = []
    instrument = None
    pages = 0
    while True:
        check_cancelled()
        # Split on UTC grid boundaries so a fully enclosed candle cannot straddle pages.
        end = min(stop, cursor // tf * tf + page_span)
        if end <= cursor:
            # Resolve metadata even when the interval has no eligible observations.
            end = min(request.end_ms, cursor + tf)
        result = read_history(provider, replace(request, start_ms=cursor, end_ms=end))
        if instrument is not None and instrument != result.instrument:
            raise ValueError("Instrument metadata changed during download.")
        instrument = result.instrument
        rows.extend(result.candles)
        pages += 1
        if end >= stop:
            break
        cursor = end
    check_cancelled()
    history = normalize_history(instrument, tf, rows)
    return catalog.publish(history, {
        "kind": "public-download", "version": 1, "provider": provider.capabilities.provider,
        "request": asdict(request), "pages": pages,
    }, check_cancelled=check_cancelled)
