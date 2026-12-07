"""Private, create-only Parquet artifacts for normalized Quanta spot candles."""

import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

import pyarrow as pa
import pyarrow.parquet as pq

from quanta_research.market_data import parse_market_record, validate_candle_for_instrument
from quanta_research.market_normalize import NormalizedHistory

_SCHEMA = pa.schema([
    pa.field(name, kind, nullable=False) for name, kind in (
        ("version", pa.int64()), ("kind", pa.string()), ("instrumentId", pa.string()),
        ("venue", pa.string()), ("provider", pa.string()), ("sourceSnapshotId", pa.string()),
        ("timeframeMs", pa.int64()), ("openTimeMs", pa.int64()), ("closeTimeMs", pa.int64()),
        ("availableTimeMs", pa.int64()), ("complete", pa.bool_()), ("open", pa.string()),
        ("high", pa.string()), ("low", pa.string()), ("close", pa.string()), ("volume", pa.string()),
    )
])
_BATCH = 4096


def _validate(row, instrument, timeframe_ms, previous):
    candle = parse_market_record(row)
    if (candle["kind"] != "candle" or not candle["complete"] or candle["timeframeMs"] != timeframe_ms
            or candle["openTimeMs"] <= previous):
        raise ValueError("Expected a chronological completed candle.")
    validate_candle_for_instrument(candle, instrument)
    return candle


def write_parquet(path: Path, history: NormalizedHistory) -> None:
    instrument = parse_market_record(history.instrument)
    if instrument["kind"] != "instrument" or type(history.timeframe_ms) is not int or history.timeframe_ms <= 0:
        raise ValueError("Invalid candle series metadata.")
    schema = _SCHEMA.with_metadata({
        b"quanta.instrument.v1": json.dumps(instrument, sort_keys=True).encode(),
        b"quanta.timeframe_ms": str(history.timeframe_ms).encode(),
    })
    with NamedTemporaryFile(dir=path.parent, prefix=".candles-", delete_on_close=False) as staged:
        with pq.ParquetWriter(staged, schema, compression="zstd", write_page_checksum=True) as writer:
            previous = -1
            for start in range(0, len(history.candles), _BATCH):
                rows = []
                for raw in history.candles[start:start + _BATCH]:
                    candle = _validate(raw, instrument, history.timeframe_ms, previous)
                    rows.append(candle)
                    previous = candle["openTimeMs"]
                writer.write_table(pa.Table.from_pylist(rows, schema=schema))
        staged.flush()
        os.fsync(staged.fileno())
        os.link(staged.name, path)


class CandleFile:
    """Context-managed, validated row batches from an existing artifact."""
    def __init__(self, path: Path):
        self.file = pq.ParquetFile(path, page_checksum_verification=True)
        try:
            schema = self.file.schema_arrow
            if not schema.equals(_SCHEMA):
                raise ValueError("Unexpected Quanta candle schema.")
            metadata = schema.metadata or {}
            self.instrument = parse_market_record(json.loads(metadata[b"quanta.instrument.v1"]))
            self.timeframe_ms = int(metadata[b"quanta.timeframe_ms"])
            if self.instrument["kind"] != "instrument" or self.timeframe_ms <= 0:
                raise ValueError("Invalid stored candle series metadata.")
        except BaseException:
            self.file.close()
            raise

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.file.close()

    def candles(self):
        previous = -1
        for batch in self.file.iter_batches(batch_size=_BATCH):
            for row in batch.to_pylist():
                candle = _validate(row, self.instrument, self.timeframe_ms, previous)
                previous = candle["openTimeMs"]
                yield candle
