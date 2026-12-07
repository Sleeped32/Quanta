from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from quanta_research.backtest_worker import reopen_result
from quanta_research.market_catalog import DatasetCatalog
from quanta_research.market_normalize import normalize_history
from quanta_research.walk_forward import run
from test_market_quality import INSTRUMENT, candle


class WalkForwardTests(unittest.TestCase):
    def test_evaluates_only_the_training_winner_on_each_later_window(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            control = root / "control"
            control.mkdir()
            catalog = DatasetCatalog(root)
            parent = catalog.publish(normalize_history(INSTRUMENT, 60_000,
                [candle(index * 60_000) for index in range(8)]), {})
            config = {
                "base": {"dataset_id": parent, "initial_cash": "100"},
                "space": {"version": 1, "parameters": {"period": {"values": [1, 2]}}},
                "train_bars": 4, "test_bars": 2, "folds": 2,
            }
            calls = []

            def replay(catalog, experiment, *_args, **_kwargs):
                role = catalog.resolve(experiment.dataset_id)[0]["acquisition"]["role"]
                calls.append((role, experiment.period))
                value = (experiment.period, 100) if role == "train" else (-10, 100)
                return {"config": {"period": experiment.period}, "metrics": {"net_return": value}}

            with patch("quanta_research.walk_forward.run_experiment", side_effect=replay):
                identity = run(root, control, config)
            self.assertEqual(calls, [("train", 1), ("train", 2), ("test", 2)] * 2)
            report = reopen_result(root / "walk-forward", identity)
            self.assertEqual(report["config"], config)
            self.assertEqual([fold["cutoffMs"] for fold in report["folds"]], [240_000, 360_000])
            for fold in report["folds"]:
                self.assertEqual(fold["selectedParameters"], {"period": 2})
                self.assertEqual(fold["testNetReturn"], [-10, 100])
                self.assertEqual(len(fold["trainingTrials"]), 2)
                self.assertEqual(reopen_result(root / "experiments", fold["testResult"])["config"]["period"], 2)

    def test_rejects_empty_training_objectives_and_future_held_out_replay(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            control = root / "control"
            control.mkdir()
            catalog = DatasetCatalog(root)
            parent = catalog.publish(normalize_history(INSTRUMENT, 60_000, [
                candle(0), dict(candle(60_000), availableTimeMs=240_000), candle(120_000),
                candle(180_000), candle(240_000), candle(300_000),
            ]), {})
            config = {
                "base": {"dataset_id": parent, "initial_cash": "100"},
                "space": {"version": 1, "parameters": {"period": {"values": [1, 2]}}},
                "train_bars": 2, "test_bars": 2, "folds": 2,
            }

            def replay(catalog, experiment, *_args, **_kwargs):
                metadata = catalog.resolve(experiment.dataset_id)[0]
                self.assertEqual(metadata["acquisition"]["role"], "train")
                self.assertEqual(metadata["rowCount"], 1)
                return {"metrics": {"net_return": None}}

            with patch("quanta_research.walk_forward.run_experiment", side_effect=replay) as replay_run:
                with self.assertRaisesRegex(ValueError, "defined training"):
                    run(root, control, config)
            self.assertEqual(replay_run.call_count, 2)
