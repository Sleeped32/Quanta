"""Read a bounded slice by Parquet row-group offsets from a verified version."""

import json
from pathlib import Path
import sys

from quanta_research.market_catalog import DatasetCatalog
from quanta_research.market_parquet import CandleFile

PAGE_SIZE = 240
_FIELDS = ["openTimeMs", "open", "high", "low", "close", "volume", "availableTimeMs"]


def chart_page(root, key, offset):
    manifest, path = DatasetCatalog(root).resolve(key)
    count = manifest["rowCount"]
    if not 0 <= offset <= count:
        raise ValueError("Invalid candle page offset.")
    rows = []
    skipped = 0
    with CandleFile(path) as source:
        if source.file.metadata.num_rows != count:
            raise ValueError("Stored row count differs from manifest.")
        for group in range(source.file.num_row_groups):
            length = source.file.metadata.row_group(group).num_rows
            if skipped + length > offset and skipped < offset + PAGE_SIZE:
                start = max(0, offset - skipped)
                table = source.file.read_row_group(group, columns=_FIELDS)
                rows.extend(table.slice(start, PAGE_SIZE - len(rows)).to_pylist())
            skipped += length
            if len(rows) == PAGE_SIZE:
                break
    return {"offset": offset, "total": count, "rows": rows}


if __name__ == "__main__":
    print(json.dumps(chart_page(Path(sys.argv[1]), sys.argv[2], int(sys.argv[3])), separators=(",", ":")))
