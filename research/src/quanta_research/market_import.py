"""Import explicit timestamp/OHLCV columns from bounded local CSV and Parquet files."""

import csv
from decimal import Decimal
from hashlib import sha256
from io import BytesIO, TextIOWrapper
from pathlib import Path
import re
import stat

import pyarrow as pa
import pyarrow.parquet as pq

from quanta_research.market_catalog import DatasetCatalog
from quanta_research.market_data import parse_market_record
from quanta_research.market_normalize import normalize_history

_FIELDS = ("open_time", "open", "high", "low", "close", "volume")
_MAX_BYTES = 64 * 1024 * 1024
_MAX_ROWS = 250_000


def _rows(data, suffix):
    if suffix == ".csv":
        with TextIOWrapper(BytesIO(data), encoding="utf-8-sig", newline="") as stream:
            reader = csv.DictReader(stream, strict=True)
            if sorted(reader.fieldnames or []) != sorted(_FIELDS):
                raise ValueError("Expected unique open_time and OHLCV columns.")
            yield from reader
    else:
        with pq.ParquetFile(BytesIO(data), thrift_string_size_limit=2**20,
                            thrift_container_size_limit=10000, arrow_extensions_enabled=False) as source:
            schema = source.schema_arrow
            if sorted(schema.names) != sorted(_FIELDS) or source.metadata.num_rows > _MAX_ROWS:
                raise ValueError("Unexpected imported Parquet columns or row count.")
            if any(not (pa.types.is_integer(f.type) or pa.types.is_string(f.type)
                        or pa.types.is_decimal(f.type)) for f in schema):
                raise ValueError("Expected integer, decimal or text columns.")
            if sum(source.metadata.row_group(i).total_byte_size
                   for i in range(source.num_row_groups)) > _MAX_BYTES:
                raise ValueError("Decoded Parquet exceeds the import budget.")
            for batch in source.iter_batches(batch_size=4096):
                yield from batch.to_pylist()


def import_history(catalog: DatasetCatalog, path: Path, metadata: object, timeframe_ms: int,
                   *, timestamp_unit: str = "ms", check_cancelled=lambda: None) -> str:
    """Import completed bars with modeled availability at exclusive close."""
    check_cancelled()
    suffix = path.suffix.lower()
    ticks = {"s": 1, "ms": 1000, "us": 1000000, "ns": 1000000000}
    if (suffix not in (".csv", ".parquet") or timestamp_unit not in ticks
            or type(timeframe_ms) is not int or timeframe_ms <= 0):
        raise ValueError("Unsupported file format, timestamp unit or timeframe.")
    width, remainder = divmod(timeframe_ms * ticks[timestamp_unit], 1000)
    if remainder:
        raise ValueError("Timeframe is not representable in the declared source units.")
    instrument = parse_market_record(metadata)
    if instrument["kind"] != "instrument":
        raise ValueError("Expected spot instrument metadata.")
    if not stat.S_ISREG(path.stat().st_mode):
        raise ValueError("Expected a regular file.")
    with path.open("rb") as stream:
        data = stream.read(_MAX_BYTES + 1)
    if len(data) > _MAX_BYTES:
        raise ValueError("File exceeds the import budget.")
    digest = sha256(data).hexdigest()

    def records():
        for index, row in enumerate(_rows(data, suffix)):
            if index >= _MAX_ROWS or set(row) != set(_FIELDS):
                raise ValueError(f"Unexpected row or column count at row {index}.")
            if index % 4096 == 0:
                check_cancelled()
            opened = row["open_time"]
            if not re.fullmatch(r"[0-9]{1,24}", str(opened)):
                raise ValueError(f"Invalid epoch timestamp at row {index}.")
            opened = int(opened)
            amounts = {k: format(row[k], "f") if isinstance(row[k], Decimal) else str(row[k])
                       for k in _FIELDS[1:]}
            yield dict(version=1, kind="candle", venue=instrument["venue"],
                       instrumentId=instrument["instrumentId"], timeframeMs=timeframe_ms,
                       provider="local-import", sourceSnapshotId="sha256:" + digest,
                       openTimeMs=opened, closeTimeMs=opened+width, availableTimeMs=opened+width,
                       complete=True, **amounts)

    history = normalize_history(instrument, timeframe_ms, records(), timestamp_unit=timestamp_unit)
    return catalog.publish(history, {"kind": "local-import", "version": 1, "format": suffix[1:],
                                    "sourceSha256": digest, "timestampUnit": timestamp_unit,
                                    "availability": "exclusive-close"}, check_cancelled=check_cancelled)
