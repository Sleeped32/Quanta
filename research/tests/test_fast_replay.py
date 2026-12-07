from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from quanta_research.experiment import Experiment, run_experiment
from quanta_research.market_catalog import DatasetCatalog
from quanta_research.market_normalize import normalize_history
from test_market_quality import INSTRUMENT, candle


class FastReplayTests(unittest.TestCase):
    def test_dense_sma_settlement_and_analytics_match_reference(self):
        prices = ("1", "1", "1.30", "1.45", "1.15", "1", "1.50", "1.45", "1.2")
        rows = [dict(candle(i * 60000), open=price, high=price, low=price, close=price)
                for i, price in enumerate(prices)]
        with TemporaryDirectory() as folder:
            catalog = DatasetCatalog(Path(folder))
            key = catalog.publish(normalize_history(INSTRUMENT, 60000, rows), {})
            config = Experiment(key, "10", period=3, fee_bps=100, slippage_bps=10)
            reference = run_experiment(catalog, config)
            fast = run_experiment(catalog, replace(config, engine="fast"))
        self.assertEqual(fast["engine"], "spot-fast-v1")
        self.assertTrue(fast["fills"])
        self.assertEqual({k: v for k, v in fast.items() if k not in ("config", "engine")},
                         {k: v for k, v in reference.items() if k not in ("config", "engine")})

    def test_dense_mode_rejects_market_gaps_before_simulating(self):
        with TemporaryDirectory() as folder:
            catalog = DatasetCatalog(Path(folder))
            key = catalog.publish(normalize_history(INSTRUMENT, 60000, [candle(0), candle(120000)]), {})
            with self.assertRaisesRegex(ValueError, "contiguous"):
                run_experiment(catalog, Experiment(key, "10", engine="fast"))
            self.assertEqual(len(run_experiment(catalog, Experiment(key, "10"))["decisions"]), 2)
