"""Run one historical experiment and atomically publish its verified result."""

from dataclasses import asdict
from fractions import Fraction
from hashlib import file_digest, sha256
import json
import os
from pathlib import Path
import re
import sys
from tempfile import NamedTemporaryFile

from quanta_research.experiment import Experiment, engine_fingerprint, run_experiment
from quanta_research.experiment_progress import publish_progress, snapshot
from quanta_research.isolated_python import ApprovedPython
from quanta_research.market_catalog import DatasetCatalog
from quanta_research.robustness import worst_window_return
from quanta_research.strategy_store import StrategyStore


def persist_result(directory, result, check_cancelled=lambda:None):
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    encoder = json.JSONEncoder(sort_keys=True,separators=(",",":"),allow_nan=False)
    digest = sha256()
    with NamedTemporaryFile(dir=directory,prefix=".staging-",delete_on_close=False) as stage:
        for chunk in encoder.iterencode(result):
            data = chunk.encode()
            digest.update(data)
            stage.write(data)
        stage.flush()
        os.fsync(stage.fileno())
        key = digest.hexdigest()
        return publish_artifact(stage.name, directory, key, check_cancelled)


def _sync_directory(directory):
    fd = os.open(directory, os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def publish_artifact(source, directory, key, check_cancelled):
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    path = directory / (key + ".json")
    check_cancelled()
    try:
        os.link(source, path)
    except FileExistsError:
        with path.open("rb") as stream:
            if file_digest(stream, "sha256").hexdigest() != key:
                raise ValueError("Corrupted existing result artifact.")
    _sync_directory(directory)
    return key


def reopen_result(directory, key):
    if not isinstance(key,str) or not re.fullmatch("[0-9a-f]{64}",key):
        raise ValueError("Invalid result ID.")
    body = (directory / (key+".json")).read_bytes()
    if sha256(body).hexdigest() != key:
        raise ValueError("Result checksum mismatch.")
    return json.loads(body)


def _ready_checkpoint(checkpoint, catalog, config):
    pointer = checkpoint / "ready"
    if not pointer.exists():
        return None
    with pointer.open() as stream:
        key = stream.read(66).strip()
    ready = reopen_result(checkpoint, key)
    if ready["config"] != asdict(config) or ready["engineSha256"] != engine_fingerprint():
        return None
    manifest, _ = catalog.resolve(config.dataset_id)
    if ready["candleSha256"] != manifest["candleSha256"]:
        raise ValueError("Checkpoint dataset differs from its pinned candles.")
    return key, ready


def _store_checkpoint(checkpoint, result):
    key = persist_result(checkpoint, result)
    with NamedTemporaryFile(dir=checkpoint, prefix=".ready-", delete_on_close=False) as stage:
        stage.write((key + "\n").encode())
        stage.flush()
        os.fsync(stage.fileno())
        Path(stage.name).replace(checkpoint / "ready")
    _sync_directory(checkpoint)
    _sync_directory(checkpoint.parent)
    _sync_directory(checkpoint.parent.parent)
    return key


def run(root, control, config, checkpoint_id=None, retry_of=None):
    def check():
        if (control / "cancel").exists():
            raise InterruptedError()

    check()
    if any(value is not None and (type(value) is not int or not 0 < value < 2**32)
           for value in (checkpoint_id, retry_of)):
        raise ValueError("Invalid checkpoint job ID.")
    checkpoint = root / "checkpoints" / str(checkpoint_id) if checkpoint_id is not None else None
    catalog = DatasetCatalog(root)
    ready = _ready_checkpoint(checkpoint, catalog, config) if checkpoint is not None else None
    resumed_checkpoint = False
    if ready is None and checkpoint is not None and retry_of is not None:
        try:
            ready = _ready_checkpoint(root / "checkpoints" / str(retry_of), catalog, config)
        except (ValueError, KeyError, OSError):
            ready = None
        if ready is not None:
            _store_checkpoint(checkpoint, ready[1])
            resumed_checkpoint = True
    if ready is None:
        strategy_store = StrategyStore(root) if config.strategy_revision_id else None
        result = run_experiment(catalog, config, check, python_worker=ApprovedPython(root),
                                strategy_store=strategy_store, report_progress=lambda value: publish_progress(control, value))
        key = _store_checkpoint(checkpoint, result) if checkpoint is not None else None
    else:
        key, result = ready
    marks = result["marks"]
    publish_progress(control, snapshot("saving", len(marks), len(marks), len(result["fills"]),
                                       marks[-1] if marks else None, result["quoteAsset"]))
    if checkpoint is not None:
        result_id = publish_artifact(checkpoint / (key + ".json"), root / "experiments", key, check)
        ratios = {"worst_window_return": worst_window_return(result)}
        for metric in ("net_return", "max_drawdown"):
            ratio = result["metrics"].get(metric)
            if ratio is not None:
                ratios[metric] = Fraction(*ratio)
        observations = {}
        for metric, ratio in ratios.items():
            if ratio is not None:
                try:
                    observations[metric] = float(ratio)
                except OverflowError:
                    continue
        try:
            (control / "objectives.json").write_text(json.dumps(observations))
            if resumed_checkpoint:
                (control / "resumed-checkpoint").touch()
        except OSError:
            # Published replays remain usable even if their planner observations are unavailable.
            pass
        return result_id
    return persist_result(root / "experiments", result, check)


if __name__ == "__main__":
    try:
        root, control, payload, *checkpoint = sys.argv[1:]
        print(run(Path(root), Path(control), Experiment(**json.loads(payload)), *map(int, checkpoint)))
    except InterruptedError:
        sys.exit(2)
    except (KeyError, ValueError, TypeError, OSError):
        sys.exit(1)
