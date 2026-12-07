"""Publish chronological train, validation and test versions from one verified dataset."""

from bisect import bisect_right
from hashlib import sha256
import json
from pathlib import Path
import sys

from quanta_research.market_catalog import DatasetCatalog
from quanta_research.market_data import Candle
from quanta_research.market_normalize import normalize_history
from quanta_research.market_parquet import CandleFile

PARTITION_KIND = "chronological-partition"
ROLES = ("train", "validation", "test")


def available_in_window(row: Candle, end: int | None) -> bool:
    available = row["availableTimeMs"]
    return row["complete"] and available is not None and (
        end is None or max(row["closeTimeMs"], available) <= end
    )


def partition_dataset(catalog: DatasetCatalog, parent: str, validation_start: int, test_start: int) -> dict:
    """Keep complete candles that close and become available before the next window opens."""
    manifest, path = catalog.resolve(parent)
    if manifest["acquisition"].get("kind") == PARTITION_KIND:
        raise ValueError("Choose a source dataset without an existing partition role.")
    timeframe = manifest["timeframeMs"]
    if (type(validation_start) is not int or type(test_start) is not int
            or not 0 < validation_start < test_start <= 9_007_199_254_740_991
            or validation_start % timeframe or test_start % timeframe):
        raise ValueError("Choose increasing UTC cutoffs on the source timeframe grid.")

    cutoffs = (validation_start, test_start)
    ends = (*cutoffs, None)
    groups: list[list[Candle]] = [[], [], []]
    excluded = [0, 0, 0]
    with CandleFile(path) as source:
        for row in source.candles():
            index = bisect_right(cutoffs, row["openTimeMs"])
            if not available_in_window(row, ends[index]):
                excluded[index] += 1
                continue
            groups[index].append(row)

    if any(not group for group in groups):
        raise ValueError("Each partition must contain at least one complete, available candle.")

    partition_id = sha256(f"{PARTITION_KIND}-v1:{parent}:{validation_start}:{test_start}".encode()).hexdigest()
    settings = {
        "kind": PARTITION_KIND, "version": 1, "partitionId": partition_id,
        "validationStartMs": validation_start, "testStartMs": test_start,
    }
    windows = [
        {"role": role, "firstOpenMs": rows[0]["openTimeMs"], "endMs": end,
         "rows": len(rows), "excluded": excluded_count}
        for role, rows, end, excluded_count in zip(ROLES, groups, ends, excluded, strict=True)
    ]
    entries = [
        (normalize_history(manifest["instrument"], timeframe, rows), {**settings, **window})
        for rows, window in zip(groups, windows, strict=True)
    ]
    ids = catalog.publish_group(entries, parent=parent)
    return {
        "parent": parent, "partitionId": partition_id,
        "validationStartMs": validation_start, "testStartMs": test_start,
        "partitions": [dict(window, id=key) for window, key in zip(windows, ids, strict=True)],
    }


if __name__ == "__main__":
    try:
        root, parent, validation_start, test_start = sys.argv[1:]
        report = partition_dataset(DatasetCatalog(Path(root)), parent, int(validation_start), int(test_start))
        print(json.dumps({"valid": True, **report}))
    except (KeyError, ValueError) as error:
        print(json.dumps({"valid": False, "error": str(error)}))
    except OSError:
        print(json.dumps({"valid": False, "error": "Could not read or publish the dataset partitions."}))
