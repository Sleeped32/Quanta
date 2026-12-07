"""Read a bounded slice by Parquet row-group offsets from a verified version."""

import json
from pathlib import Path
import sys

from quanta_research.indicators import rolling_prices
from quanta_research.market_catalog import DatasetCatalog
from quanta_research.market_parquet import CandleFile

PAGE_SIZE = 240
_FIELDS = ["openTimeMs", "open", "high", "low", "close", "volume", "availableTimeMs"]


def chart_page(root, key, offset, period=20):
    manifest, path = DatasetCatalog(root).resolve(key)
    count = manifest["rowCount"]
    if not 0 <= offset <= count:
        raise ValueError("Invalid candle page offset.")
    if type(period) is not int or not 1 <= period <= 500:
        raise ValueError("Invalid indicator period.")
    first = max(0, offset - period + 1)
    limit = PAGE_SIZE + offset - first
    rows = []
    skipped = 0
    with CandleFile(path) as source:
        if source.file.metadata.num_rows != count:
            raise ValueError("Stored row count differs from manifest.")
        for group in range(source.file.num_row_groups):
            length = source.file.metadata.row_group(group).num_rows
            if skipped + length > first and skipped < offset + PAGE_SIZE:
                start = max(0, first - skipped)
                table = source.file.read_row_group(group, columns=_FIELDS)
                rows.extend(table.slice(start, limit - len(rows)).to_pylist())
            skipped += length
            if len(rows) == limit:
                break
    for row, value in zip(rows, rolling_prices(rows, manifest["timeframeMs"], period)):
        row["indicator"] = value
    return {"offset": offset, "total": count, "rows": rows[offset-first:]}


if __name__ == "__main__":
    print(json.dumps(chart_page(Path(sys.argv[1]), sys.argv[2], int(sys.argv[3]), int(sys.argv[4])), separators=(",", ":")))
