from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from quanta_research.backtest_worker import reopen_result, run
from quanta_research.experiment import Experiment
from quanta_research.market_catalog import DatasetCatalog
from quanta_research.market_normalize import normalize_history
from quanta_research.market_regimes import MarketRegimes
from quanta_research.result_summary import summary
from test_market_quality import INSTRUMENT, candle


class MarketRegimeTests(unittest.TestCase):
    def test_labels_use_only_the_trailing_window(self):
        market = MarketRegimes(10)
        for index in range(21):
            market.observe(index * 10, (index + 1) * 10, str(100 + index))
        self.assertTrue(all(row.trend == "unclassified" for row in market.samples[:-1]))
        self.assertEqual((market.samples[-1].trend, market.samples[-1].volatility), ("up", "low"))
        prefix = market.samples[-1]
        market.observe(210, 220, "80")
        self.assertEqual((market.samples[-1].trend, market.samples[-1].volatility), ("down", "high"))
        self.assertIs(market.samples[-2], prefix)

    def test_gap_restarts_warmup_and_stale_source_does_not_rewrite_it(self):
        market = MarketRegimes(10)
        for index in range(21):
            market.observe(index * 10, (index + 1) * 10, "100")
        self.assertEqual((market.samples[-1].trend, market.samples[-1].volatility), ("range", "low"))
        market.observe(220, 230, "100")
        market.observe(210, 240, "200")
        self.assertEqual(len(market.samples), 22)
        self.assertEqual(market.samples[-1].trend, "unclassified")
        self.assertEqual(market.samples[-1].source_open_ms, 220)
        self.assertEqual(market.payload()["trendCounts"], {"unclassified": 21, "range": 1})

    def test_worker_persists_causal_samples_and_projects_latest_regime(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            rows = []
            for index in range(22):
                price = str(100 + index)
                rows.append(dict(candle(index * 60000), open=price, high=price, low=price, close=price))
            dataset = DatasetCatalog(root).publish(normalize_history(INSTRUMENT, 60000, rows), {})
            result_id = run(root, root, Experiment(dataset, "100", strategy="buy-hold"))
            artifact = reopen_result(root / "experiments", result_id)["marketRegimes"]
            view = summary(root, result_id)
            projected = view["marketRegimes"]
            self.assertEqual(view["regimePerformance"]["rows"][0]["bars"], 20)
            self.assertEqual(view["regimePerformance"]["rows"][1]["bars"], 1)
            self.assertEqual(sum(row["bars"] for row in view["regimePerformance"]["rows"]),
                             view["metrics"]["risk_return_count"])
        self.assertEqual(artifact["samples"][20]["at_ms"], 1260000)
        self.assertEqual(projected["latest"], artifact["samples"][-1])
        self.assertEqual(projected["trendCounts"], {"unclassified": 20, "up": 2})
        self.assertEqual(projected["volatilityCounts"], {"unclassified": 20, "low": 2})
