from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from quanta_research.backtest_worker import reopen_result, run
from quanta_research.experiment import Experiment
from quanta_research.market_catalog import DatasetCatalog
from quanta_research.market_normalize import normalize_history
from quanta_research.result_summary import summary
from quanta_research.return_distribution import analyze_returns

from test_market_quality import INSTRUMENT, candle


def marks(equities):
    return [{"source_open_ms": n * 60000, "at_ms": (n + 1) * 60000, "equity": equity}
            for n, equity in enumerate(equities)]


class ReturnDistributionTests(unittest.TestCase):
    def test_quartiles_histogram_and_sign_counts(self):
        distribution = analyze_returns(marks(["100", "90", "90", "99", "118.8"]), 60000)
        self.assertEqual(distribution.count, 4)
        self.assertEqual((distribution.negative, distribution.zero, distribution.positive), (1, 1, 2))
        self.assertEqual(distribution.minimum, Decimal("-0.1"))
        self.assertEqual(distribution.first_quartile, Decimal("-0.025"))
        self.assertEqual(distribution.median, Decimal("0.05"))
        self.assertEqual(distribution.third_quartile, Decimal("0.125"))
        self.assertEqual(distribution.maximum, Decimal("0.2"))
        self.assertEqual(sum(bucket.count for bucket in distribution.bins), 4)
        self.assertEqual(distribution.bins[-1].count, 1)

    def test_flat_and_missing_samples(self):
        flat = analyze_returns(marks(["100", "100", "100"]), 60000)
        self.assertEqual(flat.median, 0)
        self.assertEqual(len(flat.bins), 1)
        self.assertEqual(flat.bins[0].count, 2)
        unavailable = analyze_returns(marks(["100", "101"])[1:], 60000)
        self.assertEqual(unavailable.count, 0)
        self.assertIsNone(unavailable.median)
        self.assertEqual(unavailable.bins, ())

    def test_distribution_and_risk_use_the_same_saved_samples(self):
        prices = ("1", "1", "2", "0.50", "1")
        rows = [dict(candle(n * 60000), open=price, close=price, high=price, low=price)
                for n, price in enumerate(prices)]
        with TemporaryDirectory() as folder:
            root = Path(folder)
            dataset = DatasetCatalog(root).publish(normalize_history(INSTRUMENT, 60000, rows), {})
            result_id = run(root, root, Experiment(dataset, "10", strategy="buy-hold"))
            result = reopen_result(root / "experiments", result_id)
            projection = summary(root, result_id)
        self.assertEqual(result["metricRegistryVersion"], 12)
        self.assertEqual(result["returnDistribution"]["count"], result["metrics"]["risk_return_count"])
        self.assertEqual(projection["returnDistribution"], result["returnDistribution"])
