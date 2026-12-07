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
