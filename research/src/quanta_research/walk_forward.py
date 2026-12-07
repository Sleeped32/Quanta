"""Run rolling training searches followed by fixed held-out spot replays."""

from dataclasses import replace
from fractions import Fraction
from hashlib import sha256
from itertools import islice
import json
from pathlib import Path
import sys

from quanta_research.backtest_worker import persist_result
from quanta_research.dataset_partitions import PARTITION_KIND, available_in_window
from quanta_research.experiment import Experiment, run_experiment
from quanta_research.experiment_progress import publish_progress, snapshot
from quanta_research.grid_search import build_grid
from quanta_research.isolated_python import ApprovedPython
from quanta_research.market_catalog import DatasetCatalog
from quanta_research.market_normalize import normalize_history
from quanta_research.market_parquet import CandleFile
from quanta_research.strategy_store import StrategyStore

MAX_REPLAYS = 16
MAX_SOURCE_ROWS = 100_000


def publish_windows(catalog: DatasetCatalog, base: Experiment, train_bars: int, test_bars: int,
                    folds: int, check_cancelled) -> list[dict]:
    """Create individually pinned windows with disjoint held-out open times."""
    required = train_bars + test_bars * folds
    manifest, path = catalog.resolve(base.dataset_id)
    acquisition = manifest["acquisition"]
    if acquisition.get("kind") == PARTITION_KIND and acquisition.get("role") != "train":
        raise ValueError("Use a source or training dataset for walk-forward validation.")
    with CandleFile(path) as source:
        rows = list(islice(source.candles(), required + 1))
    if len(rows) < required:
        raise ValueError(f"This walk-forward plan requires at least {required:,} source candles.")

    entries = []
    report = []
    partition_id = sha256(f"walk-forward-v1:{base.dataset_id}:{train_bars}:{test_bars}:{folds}".encode()).hexdigest()
    for index in range(folds):
        check_cancelled()
        start = index * test_bars
        cutoff = start + train_bars
        stop = cutoff + test_bars
        cutoff_ms = rows[cutoff]["openTimeMs"]
        end_ms = rows[stop]["openTimeMs"] if stop < len(rows) else rows[stop - 1]["closeTimeMs"]
        coordinates = {"fold": index + 1, "startMs": rows[start]["openTimeMs"],
                       "cutoffMs": cutoff_ms, "endMs": end_ms}
        window = dict(coordinates)
        for role, first, last, boundary in (
            ("train", start, cutoff, cutoff_ms), ("test", cutoff, stop, end_ms),
        ):
            eligible = [row for row in rows[first:last] if available_in_window(row, boundary)]
            if not eligible:
                raise ValueError(f"Fold {index + 1} needs an eligible {role} candle.")
            normalized = normalize_history(manifest["instrument"], manifest["timeframeMs"], eligible)
            details = {
                "kind": PARTITION_KIND, "method": "walk-forward", "version": 1,
                "partitionId": partition_id, "role": role, **coordinates,
                "excluded": last - first - len(eligible),
            }
            entries.append((normalized, details))
            window[f"{role}Bars"] = len(eligible)
            window[f"{role}Excluded"] = details["excluded"]
            window[f"{role}Gaps"] = len(normalized.quality.gaps)
        report.append(window)

    ids = catalog.publish_group(entries, parent=base.dataset_id, check_cancelled=check_cancelled)
    for window, train_id, test_id in zip(report, ids[::2], ids[1::2], strict=True):
        window.update(trainDataset=train_id, testDataset=test_id)
    return report


def run(root: Path, control: Path, config: dict) -> str:
    """Select each fold on training return and evaluate its winner once on the test window."""
    def check_cancelled():
        if (control / "cancel").exists():
            raise InterruptedError()

    check_cancelled()
    base = Experiment(**config["base"])
    train_bars, test_bars, folds = (config[key] for key in ("train_bars", "test_bars", "folds"))
    if (any(type(value) is not int for value in (train_bars, test_bars, folds))
            or min(train_bars, test_bars) < 1 or not 2 <= folds <= 8
            or train_bars + test_bars * folds > MAX_SOURCE_ROWS):
        raise ValueError("Use two to eight folds with positive windows and at most 100,000 source candles.")
    grid = build_grid(base, config["space"])["trials"]
    total = folds * (len(grid) + 1)
    if total > MAX_REPLAYS:
        raise ValueError("The training grid and held-out windows may use at most 16 replays.")

    publish_progress(control, snapshot("preparing", total))
    catalog = DatasetCatalog(root)
    windows = publish_windows(catalog, base, train_bars, test_bars, folds, check_cancelled)
    python_worker = ApprovedPython(root)
    strategy_store = StrategyStore(root) if base.strategy_revision_id else None
    processed = 0

    def replay(experiment):
        nonlocal processed
        check_cancelled()
        result = run_experiment(catalog, experiment, check_cancelled,
                                python_worker=python_worker, strategy_store=strategy_store)
        identity = persist_result(root / "experiments", result, check_cancelled)
        processed += 1
        publish_progress(control, snapshot("replaying", total, processed))
        return result["metrics"]["net_return"], identity

    for window in windows:
        training = []
        best = None
        for trial in grid:
            candidate = Experiment(**trial["config"])
            net_return, identity = replay(replace(candidate, dataset_id=window["trainDataset"]))
            training.append({"parameters": trial["parameters"], "netReturn": net_return, "result": identity})
            if net_return is not None:
                score = Fraction(*net_return)
                if best is None or score > best[0]:
                    best = (score, candidate, trial["parameters"])
        if best is None:
            raise ValueError(f"Fold {window['fold']} has no defined training net return.")
        _, picked, parameters = best
        observed, identity = replay(replace(picked, dataset_id=window["testDataset"]))
        window.update(trainingTrials=training, selectedParameters=parameters,
                      testNetReturn=observed, testResult=identity)
    publish_progress(control, snapshot("saving", total, processed))
    return persist_result(root / "walk-forward", {
        "version": 1, "objective": "maximize_net_return", "windowPolicy": "rolling_disjoint_test_v1",
        "config": config, "folds": windows,
    }, check_cancelled)


if __name__ == "__main__":
    try:
        root, control, request, *_ = sys.argv[1:]
        print(run(Path(root), Path(control), json.loads(request)))
    except InterruptedError:
        sys.exit(2)
    except (KeyError, ValueError, TypeError, OSError):
        sys.exit(1)
