"""Acquire and reopen the Quanta Lab Binance BTC/USDT spot history fixture."""

import argparse
import csv
import hashlib
import io
import json
import re
import time
import zipfile
from contextlib import closing
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal, InvalidOperation
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import urlopen

import duckdb
import pyarrow as pa
import pyarrow.parquet as pq
from storage_probe import CANDLE_SCHEMA, Store, fingerprint

FIRST_DAY = date(2025, 1, 1)
MINUTE = 60_000
DAY_MS = 1_440 * MINUTE
SCALE = 100_000_000
MAX_DAY_COUNT = 14
MAX_RESPONSE = 2 * 1024 * 1024
MAX_CSV = 4 * 1024 * 1024
PAGE_SIZE = 2_000
SOURCE = "binance-vision-btcusdt-1m-v1"
BASE_URL = "https://data.binance.vision/data/spot/daily/klines/BTCUSDT/1m"


def utc_ms(day: date) -> int:
    return int(datetime.combine(day, datetime.min.time(), UTC).timestamp()) * 1_000


def download(url: str) -> bytes:
    """Retry transient failures with a bounded delay and response size."""
    for attempt in range(3):
        delay = 2**attempt
        try:
            with urlopen(url, timeout=10) as response:
                body = response.read(MAX_RESPONSE + 1)
            if len(body) > MAX_RESPONSE:
                raise ValueError("Archive response exceeds its size limit")
            return body
        except HTTPError as error:
            status = error.code
            retry_after = error.headers.get("Retry-After")
            error.close()
            if status != 429 and not 500 <= status <= 599:
                raise ValueError(
                    f"Archive download failed with HTTP {status}"
                ) from error
            if retry_after is not None:
                if (
                    not retry_after.isascii()
                    or not retry_after.isdecimal()
                    or len(retry_after) > 2
                ):
                    raise ValueError("Archive retry delay is unsupported") from error
                delay = max(delay, int(retry_after))
                if delay > 5:
                    raise ValueError("Archive retry delay exceeds the limit") from error
        except (URLError, TimeoutError, ConnectionError):
            pass
        if attempt < 2:
            time.sleep(delay)
    raise ValueError("Archive download exhausted three attempts")


def fixed_point(text: str) -> int:
    if not re.fullmatch(r"[0-9]{1,9}(?:\.[0-9]{1,8})?", text):
        raise ValueError("Unsupported candle precision or magnitude")
    try:
        value = Decimal(text) * SCALE
        if (
            not value.is_finite()
            or not 0 <= value < 2**53
            or value != value.to_integral_value()
        ):
            raise ValueError("Unsupported candle precision or magnitude")
        return int(value)
    except InvalidOperation as error:
        raise ValueError("Invalid candle value") from error


def normalize(
    day: date, body: bytes, as_of_ms: int
) -> tuple[list[tuple[int, ...]], int]:
    """Strictly normalize post-2024 Binance Spot daily klines and require coverage."""
    start_day = utc_ms(day)
    closes_by = min(start_day + DAY_MS, as_of_ms)
    entries = {}
    duplicates = 0
    try:
        with zipfile.ZipFile(io.BytesIO(body)) as zipped:
            members = zipped.infolist()
            if (
                len(members) != 1
                or members[0].filename != f"BTCUSDT-1m-{day}.csv"
                or members[0].file_size > MAX_CSV
            ):
                raise ValueError("Unexpected archive member or size")
            with zipped.open(members[0]) as binary:
                for columns in csv.reader(io.TextIOWrapper(binary, encoding="ascii")):
                    if len(columns) != 12:
                        raise ValueError("Unexpected Binance kline schema")
                    start_us, end_us = int(columns[0]), int(columns[6])
                    if (
                        start_us % (MINUTE * 1_000)
                        or end_us != start_us + MINUTE * 1_000 - 1
                    ):
                        raise ValueError("Invalid UTC candle interval")
                    start = start_us // 1_000
                    if not start_day <= start < start_day + DAY_MS:
                        raise ValueError("Candle outside its UTC archive day")
                    if start + MINUTE > closes_by:
                        continue
                    opened, high, low, closed, volume = map(fixed_point, columns[1:6])
                    if (
                        not 0
                        < low
                        <= min(opened, closed)
                        <= max(opened, closed)
                        <= high
                    ):
                        raise ValueError("Invalid candle OHLC bounds")
                    row = (start, start + MINUTE, opened, high, low, closed, volume)
                    prior = entries.get(start)
                    if prior is not None:
                        if prior != row:
                            raise ValueError(f"Candle conflict at {start}")
                        duplicates += 1
                    entries[start] = row
    except (zipfile.BadZipFile, UnicodeError) as error:
        raise ValueError("Invalid candle archive") from error
    required = range(
        start_day, max(start_day, closes_by - (closes_by % MINUTE)), MINUTE
    )
    if sorted(entries) != list(required):
        raise ValueError("Candle gap in requested UTC coverage")
    return [entries[index] for index in required], duplicates


def fetch_day(day: date) -> tuple[pa.Table, dict]:
    filename = f"BTCUSDT-1m-{day}.zip"
    url = f"{BASE_URL}/{filename}"
    expected = download(f"{url}.CHECKSUM").decode("ascii").split()
    body = download(url)
    sha256 = hashlib.sha256(body).hexdigest()
    if expected != [sha256, filename]:
        raise ValueError(f"Archive checksum mismatch for {day}")
    rows, duplicates = normalize(day, body, utc_ms(day) + DAY_MS)
    table = pa.Table.from_arrays(list(zip(*rows)), schema=CANDLE_SCHEMA)
    return table, {
        "day": str(day),
        "url": url,
        "archive_sha256": sha256,
        "bytes": len(body),
        "duplicates": duplicates,
        "rows": table.num_rows,
    }


def market_manifest(
    store: Store, dataset_id: str | None = None
) -> tuple[str, dict] | None:
    """Select the longest contiguous import, or a specific prior version."""
    row = store.db.execute(
        """SELECT id, manifest FROM datasets
           WHERE json_extract(manifest, '$.source') = ? AND (? IS NULL OR id = ?)
           ORDER BY json_extract(manifest, '$.rows') DESC, id LIMIT 1""",
        (SOURCE, dataset_id, dataset_id),
    ).fetchone()
    return (row[0], json.loads(row[1])) if row else None


def acquire(root: Path, through: date) -> dict:
    """Append complete daily archives and keep each published version addressable."""
    if (
        not 0 <= (through - FIRST_DAY).days < MAX_DAY_COUNT
        or through >= datetime.now(UTC).date()
    ):
        raise ValueError(
            f"Choose a completed archive day within {MAX_DAY_COUNT} days of {FIRST_DAY}"
        )
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    with Store(root) as store:
        current = market_manifest(store)
        start = FIRST_DAY
        parts = []
        pages = []
        if current is not None:
            prior_id, prior = current
            last = date.fromisoformat(prior["through"])
            if through <= last:
                return {"id": prior_id, "manifest": prior, "pages_fetched": 0}
            parts.append(pq.ParquetFile(store.dataset(prior_id).path).read())
            pages.extend(prior["pages"])
            start = last + timedelta(days=1)
        fetched = (through - start).days + 1
        for offset in range(fetched):
            table, page = fetch_day(start + timedelta(days=offset))
            parts.append(table)
            pages.append(page)
        candles = pa.concat_tables(parts)
        dataset_id = store.publish_candles(
            candles,
            {
                "source": SOURCE,
                "venue": "Binance",
                "market": "spot",
                "instrument": "BTC/USDT",
                "interval_ms": MINUTE,
                "start_ms": utc_ms(FIRST_DAY),
                "through": str(through),
                "price_tick": "0.00000001",
                "quantity_atom": "0.00000001",
                "rows": candles.num_rows,
                "gaps": 0,
                "pages": pages,
            },
        )
        _, manifest = market_manifest(store, dataset_id)
        return {"id": dataset_id, "manifest": manifest, "pages_fetched": fetched}


def market_window(
    root: Path, until: int = 0, *, dataset_id: str | None = None
) -> dict | None:
    """Read a bounded historical window from the catalogued Parquet snapshot."""
    if until < 0:
        raise ValueError("Invalid historical window")
    if not root.exists():
        return None
    with Store(root).read_snapshot() as store:
        current = market_manifest(store, dataset_id)
        if current is None:
            if dataset_id is not None:
                raise ValueError("Historical dataset is unavailable")
            return None
        identity, manifest = current
        artifact = store.dataset(identity)
        if (
            manifest["schema"] != "candle-v1"
            or manifest["artifact_sha256"] != artifact.sha256
            or fingerprint(manifest) != identity
        ):
            raise ValueError("Historical manifest mismatch")
        path = artifact.path
        count = manifest["rows"]
        end = min(count, until or count)
        start = max(0, end - PAGE_SIZE)
        first_ms = manifest["start_ms"]
        with closing(duckdb.connect(config={"threads": 1})) as query:
            cursor = query.execute(
                """SELECT open_time_ms // 1000 AS time, open_ticks / 1e8 AS open,
                          high_ticks / 1e8 AS high, low_ticks / 1e8 AS low,
                          close_ticks / 1e8 AS close, volume_atoms / 1e8 AS volume,
                          (close_ticks / peak - 1) * 100 AS drawdown
                   FROM (
                       SELECT *, max(close_ticks) OVER (ORDER BY open_time_ms
                           ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS peak
                       FROM read_parquet(?) WHERE open_time_ms < ?
                   ) WHERE open_time_ms >= ? ORDER BY open_time_ms LIMIT ?""",
                [
                    str(path),
                    first_ms + end * MINUTE,
                    first_ms + start * MINUTE,
                    PAGE_SIZE,
                ],
            )
            names = [column[0] for column in cursor.description]
            rows = [dict(zip(names, row, strict=True)) for row in cursor.fetchall()]
        if len(rows) != end - start:
            raise ValueError("Historical window does not match catalogued coverage")
        return {
            "id": identity,
            "count": count,
            "start": start,
            "end": end,
            "rows": rows,
        }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument(
        "through", type=date.fromisoformat, help="last complete UTC day"
    )
    arguments = parser.parse_args()
    print(json.dumps(acquire(arguments.root, arguments.through), indent=2))
