"""Preflight fast replay against the actual pinned strategy and dataset."""

import json
from pathlib import Path
import sys

from quanta_research.experiment import Experiment, resolve_experiment_definition
from quanta_research.fast_replay import FastUnsupported, dense_candles, fast_price_fields
from quanta_research.market_catalog import DatasetCatalog
from quanta_research.market_parquet import CandleFile
from quanta_research.strategy_store import StrategyStore
from quanta_research.structured_strategy import compile_strategy


def check_compatibility(root: Path, config: Experiment) -> dict:
    """Return a reasoned fast-engine decision without executing strategy code."""
    try:
        price_fields = fast_price_fields(config.strategy)
        if config.strategy == "structured":
            store = StrategyStore(root) if config.strategy_revision_id else None
            definition, revision = resolve_experiment_definition(config, store)
            plan = compile_strategy(definition)
            if revision is not None and plan.revision != revision:
                raise ValueError("The published strategy requires a compatible compiler.")
            price_fields = fast_price_fields(config.strategy, plan)
        _, path = DatasetCatalog(root).resolve(config.dataset_id)
        with CandleFile(path) as source:
            count = sum(1 for _ in dense_candles(source, lambda: None, price_fields))
    except FastUnsupported as error:
        return {
            "compatible": False, "reason": error.reason, "message": str(error),
            "referenceAllowed": error.reason not in ("structured_timeframe", "structured_precision"),
        }
    return {"compatible": True, "reason": None, "message": f"Fast replay verified for {count:,} candles.",
            "referenceAllowed": True}


if __name__ == "__main__":
    root = Path(sys.argv[1])
    config = Experiment(**json.loads(sys.argv[2]))
    print(json.dumps(check_compatibility(root, config)))
