from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from quanta_research import backtest_worker
from quanta_research.experiment import Experiment
from quanta_research.market_catalog import DatasetCatalog
from quanta_research.market_normalize import normalize_history
from test_market_quality import INSTRUMENT, candle


class ExperimentCheckpointTests(unittest.TestCase):
    def test_cancelled_publication_retains_reusable_verified_checkpoint(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            control = root / "control"
            control.mkdir()
            catalog = DatasetCatalog(root)
            key = catalog.publish(normalize_history(INSTRUMENT, 60000, [candle(0), candle(60000)]), {})
            config = Experiment(key, "10", strategy="buy-hold")
            real_publish = backtest_worker.publish_artifact

            def cancel_before_final_link(source, directory, identity, check):
                if directory == root / "experiments":
                    (control / "cancel").touch()
                return real_publish(source, directory, identity, check)

            with patch.object(backtest_worker, "publish_artifact", side_effect=cancel_before_final_link):
                with self.assertRaises(InterruptedError):
                    backtest_worker.run(root, control, config, checkpoint_id=5)
            self.assertEqual(list((root / "experiments").glob("*.json")), [])
            ready = root / "checkpoints" / "5" / "ready"
            candidate = ready.read_text().strip()
            (control / "cancel").unlink()

            with patch.object(backtest_worker, "run_experiment", side_effect=AssertionError("Replayed checkpoint")):
                self.assertEqual(backtest_worker.run(root, control, config, checkpoint_id=6, retry_of=5), candidate)
            self.assertTrue((control / "resumed-checkpoint").is_file())
            result = backtest_worker.reopen_result(root / "experiments", candidate)
            self.assertEqual(result["config"]["initial_cash"], "10")
            different = backtest_worker.run(root, control, replace(config, initial_cash="20"), checkpoint_id=5)
            self.assertNotEqual(different, candidate)
            self.assertEqual(backtest_worker.reopen_result(root / "experiments", different)["config"]["initial_cash"], "20")

    def test_cancel_before_replay_creates_no_checkpoint(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "cancel").touch()
            with self.assertRaises(InterruptedError):
                backtest_worker.run(root, root, Experiment("a" * 64, "10"), checkpoint_id=1)
            self.assertFalse((root / "checkpoints").exists())
