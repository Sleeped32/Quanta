"""Prepare a bounded interactive timeline from an immutable historical dataset."""

from itertools import islice
import json
from pathlib import Path
import signal
import sys

from quanta_research.manual_replay import INITIAL_CASH
from quanta_research.market_catalog import DatasetCatalog
from quanta_research.market_parquet import CandleFile
from quanta_research.simulation_clock import OpenEvent, market_events

MAX_REPLAY_BARS = 10_000


def prepare_timeline(
    catalog: DatasetCatalog, dataset: str, start_ms: int, limit: int, strategy_selection: str | None = None,
) -> dict:
    """Select completed candles by UTC open, then order their events by availability."""
    if (type(start_ms) is not int or not 0 <= start_ms <= 9_007_199_254_740_991
            or type(limit) is not int or not 1 <= limit <= MAX_REPLAY_BARS):
        raise ValueError("Choose a valid UTC start and a replay window of up to 10,000 candles.")
    manifest, artifact = catalog.resolve(dataset)
    with CandleFile(artifact) as source:
        rows = list(islice((row for row in source.candles()
                            if row["openTimeMs"] >= start_ms and row["complete"]), limit + 1))
    if not rows:
        raise ValueError("There is no complete candle at or after the selected start.")
    instrument = manifest["instrument"]
    timeline = []
    for event in market_events(instrument, manifest["timeframeMs"], rows[:limit]):
        if isinstance(event, OpenEvent):
            timeline.append({"kind": "open", "atMs": event.time_ms, "price": event.price})
        else:
            fields = ("openTimeMs", "closeTimeMs", "open", "high", "low", "close", "volume")
            timeline.append({"kind": "close", "atMs": event.time_ms,
                             "candle": {key: event.candle[key] for key in fields}})
    strategy = None
    if strategy_selection is not None:
        from quanta_research.strategy_replay import resolve_replay_strategy

        strategy = resolve_replay_strategy(catalog.root, strategy_selection, manifest["timeframeMs"])
    return {
        "strategy": strategy, "startMs": start_ms,
        "datasetId": dataset, "instrument": instrument["instrumentId"], "venue": instrument["venue"],
        "instrumentSpec": instrument, "initialCash": str(INITIAL_CASH),
        "timeframeMs": manifest["timeframeMs"], "more": len(rows) > limit,
        "events": timeline,
    }


if __name__ == "__main__":
    signal.alarm(30)
    try:
        root, dataset, start, limit, *strategy = sys.argv[1:]
        report = prepare_timeline(
            DatasetCatalog(Path(root)), dataset, int(start), int(limit), strategy[0] if strategy else None,
        )
        print(json.dumps({"valid": True, **report}))
    except ValueError as error:
        print(json.dumps({"valid": False, "error": str(error)}))
    except (KeyError, OSError):
        print(json.dumps({"valid": False, "error": "Could not verify the pinned historical dataset."}))
