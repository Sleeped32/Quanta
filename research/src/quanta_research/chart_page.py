"""Read a bounded slice by Parquet row-group offsets from a verified version."""

from argparse import ArgumentParser
import json
from pathlib import Path

from pyarrow.compute import index

from quanta_research.indicators import rolling_prices
from quanta_research.market_catalog import DatasetCatalog
from quanta_research.market_parquet import CandleFile

PAGE_SIZE = 240
_FIELDS = ["openTimeMs", "open", "high", "low", "close", "volume", "availableTimeMs"]


def _candle_index(source: CandleFile, open_ms: int) -> int:
    skipped = 0
    for group in range(source.file.num_row_groups):
        column = source.file.read_row_group(group, columns=["openTimeMs"])["openTimeMs"]
        found = index(column, open_ms).as_py()
        if found >= 0:
            return skipped + found
        skipped += len(column)
    raise ValueError("The evidence candle is not present in the pinned dataset.")


def chart_page(root, key, offset, period=20, focus_open_ms=None, *, comparison_period=None):
    manifest, path = DatasetCatalog(root).resolve(key)
    count = manifest["rowCount"]
    if not 0 <= offset <= count:
        raise ValueError("Invalid candle page offset.")
    periods = (period,) if comparison_period is None else (period, comparison_period)
    if any(type(window) is not int or not 1 <= window <= 500 for window in periods):
        raise ValueError("Invalid indicator period.")
    rows = []
    skipped = 0
    with CandleFile(path) as source:
        if source.file.metadata.num_rows != count:
            raise ValueError("Stored row count differs from manifest.")
        if focus_open_ms is not None:
            if type(focus_open_ms) is not int or focus_open_ms < 0:
                raise ValueError("Invalid evidence candle timestamp.")
            candle_index = _candle_index(source, focus_open_ms)
            offset = max(0, min(candle_index - PAGE_SIZE // 2, count - PAGE_SIZE))
        first = max(0, offset - max(periods) + 1)
        limit = PAGE_SIZE + offset - first
        for group in range(source.file.num_row_groups):
            length = source.file.metadata.row_group(group).num_rows
            if skipped + length > first and skipped < offset + PAGE_SIZE:
                start = max(0, first - skipped)
                table = source.file.read_row_group(group, columns=_FIELDS)
                rows.extend(table.slice(start, limit - len(rows)).to_pylist())
            skipped += length
            if len(rows) == limit:
                break
    timeframe = manifest["timeframeMs"]
    indicators = list(rolling_prices(rows, timeframe, period, include_bollinger=True))
    for row, value in zip(rows, indicators):
        row["indicator"] = value
    if comparison_period is not None:
        comparisons = indicators if comparison_period == period else rolling_prices(
            rows, timeframe, comparison_period, include_bollinger=True
        )
        for row, value in zip(rows, comparisons):
            row["comparison"] = value
    return {"offset": offset, "total": count, "rows": rows[offset-first:]}


if __name__ == "__main__":
    parser = ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("key")
    parser.add_argument("offset", type=int)
    parser.add_argument("period", type=int, nargs="?", default=20)
    parser.add_argument("focus_open_ms", type=int, nargs="?")
    parser.add_argument("--comparison-period", type=int)
    print(json.dumps(chart_page(**vars(parser.parse_args())), separators=(",", ":")))
