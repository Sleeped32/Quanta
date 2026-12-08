from decimal import Decimal
import json
import sqlite3
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from quanta_research.backtest_worker import run
from quanta_research.experiment import Experiment
from quanta_research.result_report import export_report
from quanta_research.result_summary import summary
from quanta_research.interactive_replay import prepare_timeline
from quanta_research.market_catalog import DatasetCatalog
from quanta_research.market_normalize import normalize_history
from quanta_research.market_parquet import CandleFile
from quanta_research.synthetic_market import publish_scenario, scenario_templates, verify_scenario


class SyntheticMarketTests(unittest.TestCase):
    def test_generator_publishes_valid_reproducible_market_data(self):
        settings = {
            "seed": 27, "candles": 16, "startPriceCents": 10000,
            "trendBps": 1200, "volatilityBps": 300,
        }
        with TemporaryDirectory() as folder:
            catalog = DatasetCatalog(Path(folder))
            key = publish_scenario(catalog, settings)
            self.assertEqual(key, publish_scenario(catalog, dict(settings)))
            self.assertNotEqual(key, publish_scenario(catalog, dict(settings, seed=28)))
            manifest, artifact = catalog.resolve(key)
            self.assertEqual(manifest["acquisition"]["kind"], "synthetic")
            self.assertEqual(manifest["acquisition"]["parameters"], settings)
            self.assertEqual(manifest["rowCount"], 16)
            with CandleFile(artifact) as source:
                candles = list(source.candles())
            for index, candle in enumerate(candles):
                opened, close, low, high = (Decimal(candle[name]) for name in ("open", "close", "low", "high"))
                self.assertLessEqual(low, min(opened, close))
                self.assertGreaterEqual(high, max(opened, close))
                self.assertGreater(low, 0)
                self.assertEqual(candle["availableTimeMs"], candle["closeTimeMs"])
                if index:
                    self.assertEqual(candle["openTimeMs"], candles[index - 1]["closeTimeMs"])
                    self.assertEqual(candle["open"], candles[index - 1]["close"])
            timeline = prepare_timeline(catalog, key, 0, 16)
            self.assertEqual(timeline["venue"], "synthetic")
            self.assertEqual(len(timeline["events"]), 32)
            with self.assertRaisesRegex(ValueError, "Candles"):
                publish_scenario(catalog, dict(settings, candles=0))

    def test_run_and_export_identify_synthetic_inputs(self):
        settings = {
            "seed": 9, "candles": 6, "startPriceCents": 10000,
            "trendBps": -100, "volatilityBps": 0,
        }
        with TemporaryDirectory() as folder:
            root = Path(folder)
            catalog = DatasetCatalog(root)
            dataset_id = publish_scenario(catalog, settings, template_id="steady-rise")
            control = root / "control"
            control.mkdir()
            result_id = run(root, control, Experiment(dataset_id, "10000", strategy="buy-hold"))
            self.assertTrue(summary(root, result_id)["synthetic"])
            report = export_report(root, result_id)
            source = json.loads(Path(report["manifest"]).read_text())["dataset"]["source"]
            self.assertTrue(source["synthetic"])
            self.assertEqual(source["seed"], 9)
            self.assertEqual(source["parameters"], settings)
            self.assertEqual(source["template"], {"id": "steady-rise", "version": 1})

    def test_templates_are_named_and_allow_overrides_with_versioned_provenance(self):
        templates = scenario_templates()
        self.assertIn("quiet-range", {item["id"] for item in templates})
        self.assertEqual(len(templates), len({item["id"] for item in templates}))
        quiet = next(item for item in templates if item["id"] == "quiet-range")
        settings = {**quiet["settings"], "candles": 12}
        with TemporaryDirectory() as folder:
            catalog = DatasetCatalog(Path(folder))
            key = publish_scenario(catalog, settings, template_id=quiet["id"])
            manifest, _ = catalog.resolve(key)
            self.assertEqual(manifest["acquisition"]["template"], {"id": quiet["id"], "version": quiet["version"]})
            self.assertEqual(manifest["acquisition"]["parameters"]["candles"], 12)
            self.assertNotEqual(key, publish_scenario(catalog, settings))
            with self.assertRaisesRegex(ValueError, "template"):
                publish_scenario(catalog, settings, template_id="unknown")

    def test_compound_regimes_chain_prices_across_an_explicit_gap(self):
        regimes = [
            {"candles": 2, "trendBps": 1000, "volatilityBps": 0, "gapBefore": 0},
            {"candles": 2, "trendBps": -2000, "volatilityBps": 0, "gapBefore": 2},
        ]
        settings = {
            "seed": 10, "candles": 4, "startPriceCents": 10000,
            "trendBps": 0, "volatilityBps": 0, "regimes": regimes,
        }
        with TemporaryDirectory() as folder:
            catalog = DatasetCatalog(Path(folder))
            key = publish_scenario(catalog, settings)
            self.assertEqual(key, publish_scenario(catalog, settings))
            manifest, artifact = catalog.resolve(key)
            self.assertEqual(manifest["acquisition"]["parameters"]["regimes"], regimes)
            with CandleFile(artifact) as source:
                candles = list(source.candles())
            start = candles[0]["openTimeMs"]
            self.assertEqual([item["openTimeMs"] - start for item in candles], [0, 60_000, 240_000, 300_000])
            self.assertEqual([item["close"] for item in candles], ["105", "110", "99", "88"])
            self.assertEqual(candles[2]["open"], "110")
            self.assertEqual(manifest["acquisition"]["endMs"], start + 360_000)
            with self.assertRaisesRegex(ValueError, "total"):
                publish_scenario(catalog, dict(settings, candles=5))

    def test_seed_reproduction_in_a_fresh_isolated_process(self):
        settings = {
            "seed": 27, "candles": 16, "startPriceCents": 10000,
            "trendBps": 1200, "volatilityBps": 300,
        }
        with TemporaryDirectory() as folder:
            root = Path(folder)
            catalog = DatasetCatalog(root)
            key = publish_scenario(catalog, settings, template_id="steady-rise")
            result = subprocess.run(
                [sys.executable, "-I", "-B", "-m", "quanta_research.synthetic_market", "--verify", str(root), key],
                check=True, capture_output=True, text=True,
            )
            self.assertEqual(json.loads(result.stdout), {
                "valid": True, "datasetId": key, "seed": 27, "generatorVersion": 1,
            })
            with sqlite3.connect(catalog.database) as db:
                self.assertEqual(db.execute("SELECT count(*) FROM datasets").fetchone()[0], 1)
            manifest, artifact = catalog.resolve(key)
            with CandleFile(artifact) as handle:
                rows = list(handle.candles())
            wrong = catalog.publish(normalize_history(manifest["instrument"], 60_000, rows), {
                **manifest["acquisition"], "parameters": dict(settings, seed=28),
            })
            with self.assertRaisesRegex(ValueError, "reproduce"):
                verify_scenario(catalog, wrong)
