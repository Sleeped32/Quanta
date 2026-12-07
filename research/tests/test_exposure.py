from decimal import Decimal
from fractions import Fraction
import unittest

from quanta_research.exposure import ExposureTracker
from test_trade_statistics import fills
from quanta_research.trade_statistics import analyze_trades


class ExposureTests(unittest.TestCase):
    def test_time_and_marked_inventory_use_separate_denominators(self):
        tracker = ExposureTracker()
        for equity, cash in ((10, 10), (10, 5), (0, 0), (20, 5)):
            tracker.observe(Fraction(equity), Fraction(cash))
        ledger = fills([("buy", 2, 0), ("sell", 1, 0), ("sell", 1, 0), ("buy", 1, 0)])
        exposure = tracker.summarize(analyze_trades(ledger, 240000), -60000, 240000)
        self.assertEqual(exposure.invested_ms, 180000)
        self.assertEqual(exposure.time_in_market, Fraction(3, 5))
        self.assertEqual(exposure.mark_count, 3)
        self.assertEqual(exposure.mean, Decimal("0.416666666667"))
        self.assertEqual(exposure.peak, Fraction(3, 4))

    def test_empty_period_and_zero_equity(self):
        tracker = ExposureTracker()
        tracker.observe(Fraction(0), Fraction(0))
        exposure = tracker.summarize(analyze_trades([]), 10, 10)
        self.assertIsNone(exposure.time_in_market)
        self.assertIsNone(exposure.mean)
        self.assertIsNone(exposure.peak)
        self.assertEqual(exposure.invested_ms, 0)
