import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from quanta_research.backtest_worker import run
from quanta_research.experiment import Experiment, run_experiment
from quanta_research.market_catalog import DatasetCatalog
from quanta_research.market_normalize import normalize_history
from test_market_quality import INSTRUMENT, candle


class ExperimentProgressTests(unittest.TestCase):
    def test_worker_progress_is_monotonic_and_detached_from_the_result(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            catalog = DatasetCatalog(root)
            control = root / "control"
            control.mkdir()
            dataset = catalog.publish(normalize_history(
                INSTRUMENT, 60000, [candle(i * 60000) for i in range(540)],
            ), {})
            config = Experiment(dataset, "10", strategy="buy-hold", engine="fast")
            snapshots = []
            first = run_experiment(catalog, config, report_progress=snapshots.append)
            self.assertEqual(first, run_experiment(catalog, config))
            result_id = run(root, control, config)
            self.assertTrue((root / "experiments" / f"{result_id}.json").is_file())
            saved = json.loads((control / "progress.json").read_text())

        self.assertEqual([row["phase"] for row in snapshots],
                         ["preparing", "replaying", "replaying", "replaying", "replaying", "analyzing"])
        self.assertEqual([row["processed"] for row in snapshots], [0, 0, 256, 512, 540, 540])
        self.assertEqual(snapshots[-1]["fills"], 1)
        self.assertEqual(snapshots[-1]["equity"], first["metrics"]["final_equity"])
        self.assertEqual(saved["phase"], "saving")
        self.assertEqual(saved["processed"], 540)
        self.assertEqual(saved["mark_ms"], 540 * 60000)
