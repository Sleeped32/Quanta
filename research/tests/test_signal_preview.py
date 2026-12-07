from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from quanta_research.market_catalog import DatasetCatalog
from quanta_research.market_normalize import normalize_history
from quanta_research.signal_preview import preview_signal

from test_market_quality import INSTRUMENT, candle


class SignalPreviewTests(unittest.TestCase):
    def setUp(self):
        scratch = TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.catalog = DatasetCatalog(Path(scratch.name))
        records = []
        for opened, price in [(0, "1"), (60000, "1"), (120000, "4"), (300000, "5")]:
            records.append(dict(candle(opened), open=price, high=price, low=price, close=price))
        self.dataset = self.catalog.publish(normalize_history(INSTRUMENT, 60000, records), {})
        self.definition = {
            "schema": 1, "id": "preview", "timeframe": "1m", "entry": "signal", "exit": "signal",
            "allocation": {"quantity_atoms": 100000000}, "nodes": [
                {"id": "price", "op": "close", "version": 1},
                {"id": "mean", "op": "sma", "version": 1, "input": "price", "period": 2},
                {"id": "limit", "op": "constant", "version": 1, "value": 100000000},
                {"id": "signal", "op": "gt", "version": 1, "left": "mean", "right": "limit"},
            ],
        }

    def test_preview_preserves_chronology_missing_values_and_boolean_false(self):
        page = preview_signal(self.catalog, self.dataset, self.definition, "signal", 0, 4)
        rows = page["rows"]
        self.assertEqual([row["value"] for row in rows], [None, False, True, None])
        self.assertEqual(rows[2]["available_ms"], 180000)
        self.assertEqual(rows[2]["inputs"], {"left": "250000000", "right": "100000000"})
        self.assertEqual([row["state"] for row in rows], ["unavailable", "value", "value", "unavailable"])
        self.assertEqual(page["output"], "boolean")

    def test_paging_retains_state_and_rejects_bad_requests(self):
        page = preview_signal(self.catalog, self.dataset, self.definition, "mean", 2, 1)
        self.assertEqual(page["rows"][0]["value"], "250000000")
        self.assertEqual(page["total"], 4)
        with self.assertRaisesRegex(ValueError, "component"):
            preview_signal(self.catalog, self.dataset, self.definition, "missing", 0, 1)
        with self.assertRaisesRegex(ValueError, "page"):
            preview_signal(self.catalog, self.dataset, self.definition, "signal", 0, 121)

    def test_late_close_does_not_change_the_preview_indicators(self):
        records = [dict(candle(0), availableTimeMs=180000), candle(60000), candle(120000)]
        key = self.catalog.publish(normalize_history(INSTRUMENT, 60000, records), {})
        rows = preview_signal(self.catalog, key, self.definition, "mean", 0, 3)["rows"]
        self.assertEqual([row["open_ms"] for row in rows], [60000, 0, 120000])
        self.assertEqual([row["state"] for row in rows], ["unavailable", "late", "value"])
        self.assertEqual(rows[-1]["value"], "100000000")
