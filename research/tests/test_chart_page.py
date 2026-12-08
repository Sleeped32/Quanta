from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from quanta_research.chart_page import chart_page
from quanta_research.market_catalog import DatasetCatalog
from quanta_research.market_normalize import normalize_history
from test_market_quality import INSTRUMENT, candle


class ChartPageTests(unittest.TestCase):
    def test_cross_row_group_and_tail(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            store = DatasetCatalog(root)
            key = store.publish(normalize_history(INSTRUMENT, 60000, (
                candle(i*60000) for i in range(4400))), {})
            for offset, size in [(4000, 240), (4399, 1), (4400, 0)]:
                page = chart_page(root, key, offset)
                self.assertEqual(page["total"], 4400)
                self.assertEqual([r["openTimeMs"] for r in page["rows"]],
                                 [i*60000 for i in range(offset, offset+size)])
            with self.assertRaises(ValueError):
                chart_page(root, key, -1)
            anchored = chart_page(root, key, 0, focus_open_ms=4096 * 60000)
            self.assertEqual(anchored["offset"], 3976)
            self.assertEqual(anchored["rows"][120]["openTimeMs"], 4096 * 60000)
            with self.assertRaisesRegex(ValueError, "not present"):
                chart_page(root, key, 0, focus_open_ms=4096 * 60000 + 1)

    def test_bollinger_uses_strategy_bands_across_page_offsets_and_resets_at_gap(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            prices = [(0, 3), (1, 7), (2, 3), (4, 11), (5, 11)]
            history = normalize_history(INSTRUMENT, 60000, (
                dict(candle(minute * 60000), open=str(price), high=str(price),
                     low=str(price), close=str(price))
                for minute, price in prices
            ))
            key = DatasetCatalog(root).publish(history, {})
            values = chart_page(root, key, 0, period=2)["rows"]
            overlap = chart_page(root, key, 1, period=2)["rows"]
            self.assertEqual(overlap, values[1:])
            bands = [row["indicator"] for row in values]
            self.assertIsNone(bands[0])
            self.assertEqual(bands[1]["bollinger_lower"], "1.00000000")
            self.assertEqual(bands[1]["bollinger_upper"], "9.00000000")
            self.assertEqual(bands[1]["availableTimeMs"], 120000)
            self.assertIsNone(bands[3])
            self.assertEqual(bands[4]["bollinger_lower"], "11.00000000")
            self.assertEqual(bands[4]["bollinger_upper"], "11.00000000")

    def test_comparison_uses_its_own_window_on_the_same_page(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            history = normalize_history(INSTRUMENT, 60000, (
                dict(candle(index * 60000), open=str(price), high=str(price),
                     low=str(price), close=str(price))
                for index, price in enumerate((1, 2, 3, 4, 5))
            ))
            key = DatasetCatalog(root).publish(history, {})
            page = chart_page(root, key, 2, period=2, comparison_period=4)
            rows = page["rows"]
            self.assertEqual([row["openTimeMs"] for row in rows], [120000, 180000, 240000])
            self.assertEqual(rows[0]["indicator"]["sma"], "2.5")
            self.assertIsNone(rows[0]["comparison"])
            self.assertEqual(rows[1]["indicator"]["sma"], "3.5")
            self.assertEqual(rows[1]["comparison"]["sma"], "2.5")
            standalone = chart_page(root, key, 2, period=4)["rows"]
            self.assertEqual([row["comparison"] for row in rows],
                             [row["indicator"] for row in standalone])
            self.assertNotIn("comparison", standalone[0])
            with self.assertRaisesRegex(ValueError, "indicator period"):
                chart_page(root, key, 2, comparison_period=501)
