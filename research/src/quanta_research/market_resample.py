"""Build fully observed UTC-aligned OHLCV buckets from lower-timeframe candles."""

from collections.abc import Iterable
from decimal import Decimal, localcontext
import hashlib
from itertools import groupby
import json

from quanta_research.market_data import Candle, parse_market_record
from quanta_research.market_normalize import normalize_history


def resample_history(metadata: object, source_ms: int, target_ms: int,
                     records: Iterable[object]) -> tuple[Candle, ...]:
    """Emit completed target candles at the latest contributing availability time."""
    history = normalize_history(metadata, source_ms, records)
    if (type(target_ms) is not int or not source_ms < target_ms <= 9_007_199_254_740_991
            or target_ms % source_ms):
        raise ValueError("Target timeframe must be a larger integer multiple of source timeframe.")
    providers = {row["provider"] for row in history.candles}
    if len(providers) > 1:
        raise ValueError("Resampling requires one source provider.")
    if any(row["openTimeMs"] % source_ms for row in history.candles):
        raise ValueError("Source candle is off the UTC timeframe grid.")

    result = []
    for bucket, group in groupby(history.candles, key=lambda row: row["openTimeMs"] // target_ms):
        rows = list(group)
        if len(rows) != target_ms // source_ms:
            continue
        first, last = rows[0], rows[-1]
        # Contract amounts have at most 64 characters; allow every fractional
        # place, every integer place, and all carry digits from the row count.
        with localcontext() as context:
            context.prec = 128 + len(str(len(rows)))
            volume = format(sum(Decimal(row["volume"]) for row in rows), "f")
        if "." in volume:
            volume = volume.rstrip("0").rstrip(".")
        digest = hashlib.sha256(json.dumps(rows, sort_keys=True, separators=(",", ":")).encode())
        aggregate = {
            **first, "timeframeMs": target_ms, "openTimeMs": bucket * target_ms,
            "closeTimeMs": last["closeTimeMs"], "close": last["close"],
            "high": max((row["high"] for row in rows), key=Decimal),
            "low": min((row["low"] for row in rows), key=Decimal), "volume": volume,
            "availableTimeMs": max(row["availableTimeMs"] for row in rows),
            "sourceSnapshotId": "sha256:" + digest.hexdigest(),
        }
        result.append(parse_market_record(aggregate))
    return tuple(result)
