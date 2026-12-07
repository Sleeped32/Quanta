from decimal import Decimal
from math import sqrt
from pathlib import Path
from statistics import mean, stdev
from tempfile import TemporaryDirectory
import unittest

from quanta_research.backtest_worker import reopen_result, run
from quanta_research.experiment import Experiment
from quanta_research.market_catalog import DatasetCatalog
from quanta_research.market_normalize import normalize_history
from quanta_research.risk_metrics import risk_statistics

from test_market_quality import INSTRUMENT, candle


def marks(equities):
    return [
        {"source_open_ms": i * 60000, "at_ms": (i + 1) * 60000, "equity": value}
        for i, value in enumerate(equities)
    ]


class RiskMetricsTests(unittest.TestCase):
    def test_independent_signed_returns_and_annualization(self):
        returns = [0.01, -0.01, 0.02]
        annual = sqrt(365 * 24 * 60)
        risk = risk_statistics(marks(["100", "101", "99.99", "101.9898"]), 60000)
        self.assertEqual(risk.count, 3)
        self.assertAlmostEqual(float(risk.annualized_volatility), stdev(returns) * annual, places=9)
        self.assertAlmostEqual(float(risk.sharpe), mean(returns) / stdev(returns) * annual, places=9)
        downside = sqrt(sum(min(value, 0) ** 2 for value in returns) / len(returns))
        self.assertAlmostEqual(float(risk.sortino), mean(returns) / downside * annual, places=9)

    def test_short_flat_and_gapped_series_have_explicit_limits(self):
        risk = risk_statistics(marks(["100", "100", "100"]), 60000)
        self.assertEqual(risk.annualized_volatility, Decimal(0))
        self.assertIsNone(risk.sharpe)
        self.assertIsNone(risk.sortino)
        rows = marks(["100", "101", "102", "103"])
        del rows[1]
        rows.insert(1, dict(rows[0], at_ms=90000, equity="99999"))
        risk = risk_statistics(rows, 60000)
        self.assertEqual(risk.count, 1)
        self.assertIsNone(risk.annualized_volatility)
        self.assertIsNone(risk.sharpe)
        self.assertIsNone(risk.sortino)

    def test_worker_persists_risk_observations_and_undefined_ratios(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            dataset = DatasetCatalog(root).publish(normalize_history(INSTRUMENT, 60000, [
                candle(0), candle(60000), candle(120000),
            ]), {})
            result = reopen_result(root / "experiments", run(root, root, Experiment(dataset, "10", strategy="buy-hold")))
        self.assertEqual(result["metricRegistryVersion"], 11)
        self.assertEqual(result["metrics"]["risk_return_count"], 2)
        self.assertEqual(Decimal(result["metrics"]["annualized_volatility"]), 0)
        self.assertIsNone(result["metrics"]["sharpe"])
        self.assertIsNone(result["metrics"]["sortino"])
