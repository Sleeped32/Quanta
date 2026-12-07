import unittest
from quanta_research.indicators import rolling_prices


class IndicatorTests(unittest.TestCase):
    def test_reference_windows_and_gap(self):
        rows = [dict(openTimeMs=i*1000, close=str(price), availableTimeMs=available)
                for i,price,available in [(0,2,6000),(1,4,2000),(2,9,3000),(3,8,4000),(5,7,6000)]]
        values = list(rolling_prices(rows, 1000, 3))
        self.assertEqual(values, [None, None, dict(sma="5", lowest="2", highest="9", availableTimeMs=6000),
                                  dict(sma="7", lowest="4", highest="9", availableTimeMs=4000), None])

    def test_reject_duplicate_and_invalid_period(self):
        row = dict(openTimeMs=0, close="1", availableTimeMs=1000)
        with self.assertRaises(ValueError):
            list(rolling_prices([row, row], 1000, 1))
        with self.assertRaises(ValueError):
            list(rolling_prices([], 1000, 0))
