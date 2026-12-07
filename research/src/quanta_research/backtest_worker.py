"""Run one historical experiment and atomically publish its verified result."""

from hashlib import file_digest, sha256
import json
import os
from pathlib import Path
import re
import sys
from tempfile import NamedTemporaryFile

from quanta_research.experiment import Experiment, run_experiment
from quanta_research.experiment_progress import publish_progress, snapshot
from quanta_research.isolated_python import ApprovedPython
from quanta_research.market_catalog import DatasetCatalog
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
        path = directory / (key+".json")
        check_cancelled()
        try:
            os.link(stage.name,path)
        except FileExistsError:
            with path.open("rb") as stream:
                if file_digest(stream,"sha256").hexdigest() != key:
                    raise ValueError("Corrupted existing result artifact.")
        fd = os.open(directory,os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
        return key


def reopen_result(directory, key):
    if not isinstance(key,str) or not re.fullmatch("[0-9a-f]{64}",key):
        raise ValueError("Invalid result ID.")
    body = (directory / (key+".json")).read_bytes()
    if sha256(body).hexdigest() != key:
        raise ValueError("Result checksum mismatch.")
    return json.loads(body)


def run(root, control, config):
    def check():
        if (control/"cancel").exists():
            raise InterruptedError()
    strategy_store = StrategyStore(root) if config.strategy_revision_id else None
    result = run_experiment(DatasetCatalog(root), config, check, python_worker=ApprovedPython(root),
                            strategy_store=strategy_store, report_progress=lambda value: publish_progress(control, value))
    marks = result["marks"]
    publish_progress(control, snapshot("saving", len(marks), len(marks), len(result["fills"]),
                                       marks[-1] if marks else None, result["quoteAsset"]))
    return persist_result(root/"experiments",result,check)


if __name__ == "__main__":
    try:
        root,control,payload = sys.argv[1:]
        print(run(Path(root),Path(control),Experiment(**json.loads(payload))))
    except InterruptedError:
        sys.exit(2)
    except (KeyError, ValueError, TypeError, OSError):
        sys.exit(1)
