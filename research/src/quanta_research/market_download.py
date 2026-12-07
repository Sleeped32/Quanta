"""Acquire bounded UTC pages and publish only a complete download."""

from dataclasses import asdict, replace

from quanta_research.market_catalog import DatasetCatalog
from quanta_research.market_normalize import NormalizedHistory, normalize_history
from quanta_research.market_parquet import CandleFile
from quanta_research.market_quality import Issue, QualityReport
from quanta_research.market_provider import HistoricalProvider, HistoryRequest, read_history

_MAX_ROWS = 250_000


def _validate_times(*timestamps):
    for timestamp in timestamps:
        if type(timestamp) is not int or not 0 <= timestamp <= 9_007_199_254_740_991:
            raise ValueError("Invalid request timestamp.")


def _acquire(provider: HistoricalProvider, request: HistoryRequest, check_cancelled):
    tf = request.timeframe_ms
    if tf not in provider.capabilities.timeframes_ms or type(tf) is not int:
        raise ValueError("Unsupported timeframe.")
    _validate_times(request.start_ms, request.end_ms, request.as_of_ms)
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
    return history, {
        "kind": "public-download", "version": 1, "provider": provider.capabilities.provider,
        "request": asdict(request), "pages": pages,
    }


def download_history(catalog: DatasetCatalog, provider: HistoricalProvider, request: HistoryRequest,
                     *, check_cancelled=lambda: None) -> str:
    history, acquisition = _acquire(provider, request, check_cancelled)
    return catalog.publish(history, acquisition, check_cancelled=check_cancelled)


def extend_history(catalog: DatasetCatalog, parent: str, provider: HistoricalProvider,
                   end_ms: int, as_of_ms: int, *, check_cancelled=lambda: None) -> str:
    """Append after the final stored close, preserving the complete parent prefix."""
    check_cancelled()
    _validate_times(end_ms, as_of_ms)
    manifest, path = catalog.resolve(parent)
    acquisition = manifest["acquisition"]
    if (acquisition.get("kind") not in ("public-download", "public-extension")
            or acquisition["provider"] != provider.capabilities.provider):
        raise ValueError("Parent is unavailable for this provider.")
    original = HistoryRequest(**acquisition["request"])
    if end_ms < original.end_ms or as_of_ms < original.as_of_ms:
        raise ValueError("An extension cannot shorten the range or move the cutoff backwards.")
    if end_ms - original.start_ms > _MAX_ROWS * original.timeframe_ms:
        raise ValueError("Combined version exceeds the in-memory row budget.")
    with CandleFile(path) as source:
        prefix = tuple(source.candles())
    start = prefix[-1]["closeTimeMs"] if prefix else original.start_ms
    if min(end_ms, as_of_ms) < start + original.timeframe_ms:
        return parent
    request = replace(original, start_ms=start, end_ms=end_ms, as_of_ms=as_of_ms)
    suffix, details = _acquire(provider, request, check_cancelled)
    if suffix.instrument != manifest["instrument"]:
        raise ValueError("Instrument metadata differs from the parent.")
    if not suffix.candles:
        return parent

    previous = manifest["quality"]
    issues = tuple(Issue(**i) for i in previous["issues"]) + tuple(
        replace(issue, row=issue.row + previous["rows"]) for issue in suffix.quality.issues)
    gaps = [tuple(gap) for gap in previous["gaps"]]
    if prefix and suffix.candles[0]["openTimeMs"] > start:
        gaps.append((start, suffix.candles[0]["openTimeMs"]))
    candles = prefix + suffix.candles
    quality = QualityReport(previous["rows"] + suffix.quality.rows, len(candles), issues,
                            tuple(gaps) + suffix.quality.gaps)
    combined = NormalizedHistory(suffix.instrument, suffix.timeframe_ms, candles, quality)
    details.update(kind="public-extension", deltaRequest=asdict(request),
                   request=asdict(replace(request, start_ms=original.start_ms)))
    return catalog.publish(combined, details, parent=parent, check_cancelled=check_cancelled)
