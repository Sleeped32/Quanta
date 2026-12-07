from fractions import Fraction
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from quanta_research.backtest_worker import reopen_result, run
from quanta_research.drawdown_analysis import analyze_drawdowns
from quanta_research.experiment import Experiment
from quanta_research.market_catalog import DatasetCatalog
from quanta_research.market_normalize import normalize_history
from quanta_research.result_summary import summary

from test_market_quality import INSTRUMENT, candle


def marks(values):
    return [{"at_ms": 60000 * (n + 1), "equity": str(value)} for n, value in enumerate(values)]


class DrawdownAnalysisTests(unittest.TestCase):
    def test_exact_peak_trough_recovery_and_open_episode(self):
        report = analyze_drawdowns(marks([100, 95, 90, 100, 102, 101, 102, 100]), Fraction(100))
        self.assertEqual(len(report.episodes), 3)
        self.assertEqual(report.max_depth, Fraction(1, 10))
        deep = report.episodes[report.deepest_index]
        self.assertEqual((deep.peak_ms, deep.trough_ms, deep.recovered_ms), (60000, 180000, 240000))
        self.assertEqual(deep.duration_ms, 180000)
        open_episode = report.episodes[-1]
        self.assertIsNone(open_episode.recovered_ms)
        self.assertEqual(open_episode.duration_ms, 60000)
        self.assertEqual(open_episode.depth, Fraction(1, 51))

    def test_no_drawdown_and_missing_positive_baseline(self):
        self.assertEqual(analyze_drawdowns(marks([100, 100, 101]), Fraction(100)).max_depth, 0)
        self.assertIsNone(analyze_drawdowns(marks([0, 0]), Fraction(0)).max_depth)
        self.assertIsNone(analyze_drawdowns([], Fraction(100)).longest_index)

    def test_worker_publishes_drawdown_observations_and_results_projects_the_episode(self):
        prices = ("1", "1", "0.80", "1", "0.90")
        rows = [dict(candle(n * 60000), open=price, close=price, high=price, low=price)
                for n, price in enumerate(prices)]
        with TemporaryDirectory() as folder:
            root = Path(folder)
            key = DatasetCatalog(root).publish(normalize_history(INSTRUMENT, 60000, rows), {})
            result_id = run(root, root, Experiment(key, "10", strategy="buy-hold"))
            result = reopen_result(root / "experiments", result_id)
            projection = summary(root, result_id)
        self.assertEqual(result["metrics"]["max_drawdown"], [1, 5])
        self.assertEqual(result["metrics"]["max_drawdown_duration_ms"], 120000)
        self.assertEqual(projection["drawdowns"]["count"], 2)
        self.assertEqual(projection["drawdowns"]["deepest"]["depth"], [1, 5])
        self.assertEqual(projection["drawdowns"]["deepest"]["trough_source_open_ms"], 120000)
        self.assertIsNone(projection["drawdowns"]["open"]["recovered_ms"])
