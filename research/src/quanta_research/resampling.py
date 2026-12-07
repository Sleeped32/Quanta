"""Reproducible moving-block bootstrap of historical marked-equity returns."""

from decimal import Decimal, localcontext
import json
from pathlib import Path
from random import Random
import signal
import sys

from quanta_research.risk_metrics import contiguous_mark_pairs

MAX_DRAWS = 2_000_000


def resample_equity(marks: list[dict], timeframe_ms: int, *, paths: int, steps: int, block: int, seed: int) -> dict:
    """Compound sampled contiguous blocks into independent hypothetical equity paths."""
    if (any(type(value) is not int for value in (paths, steps, block, seed))
            or not 1 <= paths <= 512 or not 2 <= block <= min(256, steps)
            or not 2 <= steps <= 100_000 or not 0 <= seed < 2**32 or paths * steps > MAX_DRAWS):
        raise ValueError("Choose valid paths, horizon, block and seed with at most 2,000,000 total steps.")

    rng = Random(seed)
    outcomes = []
    with localcontext() as context:
        context.prec = 34
        context.Emax = 9_999_999
        context.Emin = -9_999_999
        factors: list[Decimal] = []
        starts: list[int] = []
        last = None
        run = 0
        for previous, mark in contiguous_mark_pairs(marks, timeframe_ms):
            opening, closing = Decimal(previous["equity"]), Decimal(mark["equity"])
            if opening <= 0 or closing < 0:
                last = None
                continue
            run = run + 1 if previous is last else 1
            last = mark
            factors.append(closing / opening)
            if run >= block:
                starts.append(len(factors) - block)
        if not starts:
            raise ValueError("The result has no contiguous equity return block of the selected length.")

        for _ in range(paths):
            equity = peak = Decimal(1)
            drawdown = Decimal(0)
            for consumed in range(0, steps, block):
                start = rng.choice(starts)
                for factor in factors[start:start + min(block, steps - consumed)]:
                    equity *= factor
                    peak = max(peak, equity)
                    drawdown = max(drawdown, 1 - equity / peak)
            outcomes.append({"netReturn": format(equity - 1, ".16g"), "maxDrawdown": format(drawdown, ".16g")})
    return {
        "version": 1, "method": "moving_block", "seed": seed, "paths": paths, "steps": steps,
        "block": block, "timeframeMs": timeframe_ms, "availableReturns": len(factors),
        "eligibleBlocks": len(starts), "outcomes": outcomes,
    }


def run(root: Path, result_id: str, settings: dict) -> dict:
    """Verify the source and persist a content-addressed simulation report."""
    from quanta_research.backtest_worker import persist_result, reopen_result
    from quanta_research.market_catalog import DatasetCatalog

    source = reopen_result(root / "experiments", result_id)
    dataset_id = source["config"]["dataset_id"]
    manifest, _ = DatasetCatalog(root).resolve(dataset_id)
    report = {
        "resultId": result_id, "datasetId": dataset_id,
        **resample_equity(source["marks"], manifest["timeframeMs"], **settings),
    }
    identity = persist_result(root / "resampling", report)
    return {**report, "id": identity}


if __name__ == "__main__":
    signal.alarm(20)
    try:
        root, identity, settings = sys.argv[1:]
        print(json.dumps({"valid": True, **run(Path(root), identity, json.loads(settings))}))
    except ValueError as error:
        print(json.dumps({"valid": False, "error": str(error)}))
    except (KeyError, TypeError, OSError):
        print(json.dumps({"valid": False, "error": "Could not read the pinned replay or save a resampling report."}))
