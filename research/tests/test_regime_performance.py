from decimal import Decimal
from fractions import Fraction
import unittest

from quanta_research.market_regimes import RegimeSample
from quanta_research.regime_performance import analyze_regime_performance
from quanta_research.trade_statistics import ClosedTrade


class RegimePerformanceTests(unittest.TestCase):
    def test_interval_uses_starting_regime_and_trade_uses_entry_regime(self):
        marks = [
            {"at_ms": at, "source_open_ms": at - 10, "equity": equity}
            for at, equity in ((10, "100"), (20, "105"), (30, "100"), (50, "80"))
        ]
        samples = [
            RegimeSample(10, 0, "unclassified", "unclassified"),
            RegimeSample(20, 10, "up", "low"),
            RegimeSample(30, 20, "down", "high"),
            RegimeSample(50, 40, "unclassified", "unclassified"),
        ]
        trades = [ClosedTrade(20, 50, (2, 3), Fraction(-4))]
        rows = {(row["trend"], row["volatility"]): row
                for row in analyze_regime_performance(marks, samples, trades, 10)["rows"]}
        warmup = rows["unclassified", "unclassified"]
        rising = rows["up", "low"]
        self.assertEqual((warmup["bars"], warmup["bar_pnl"], warmup["mean_bar_return"]), (1, 5, Decimal(".05")))
        self.assertEqual((rising["bars"], rising["bar_pnl"], rising["mean_bar_return"]),
                         (1, -5, Decimal("-.047619047619")))
        self.assertEqual((rising["closed_trades"], rising["closed_trade_pnl"]), (1, -4))
        self.assertNotIn(("down", "high"), rows)

    def test_zero_baseline_and_open_trade_leave_return_rows_empty(self):
        marks = [
            {"at_ms": 10, "source_open_ms": 0, "equity": "0"},
            {"at_ms": 20, "source_open_ms": 10, "equity": "0"},
        ]
        self.assertEqual(analyze_regime_performance(marks, [], [], 10)["rows"], [])
