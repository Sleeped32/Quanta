from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from quanta_research.interactive_replay import prepare_timeline
from quanta_research.market_catalog import DatasetCatalog
from quanta_research.market_normalize import normalize_history
from test_market_quality import INSTRUMENT, candle


class InteractiveReplayTests(unittest.TestCase):
    def test_timeline_preserves_availability_order_and_open_event_payload(self):
        with TemporaryDirectory() as folder:
            catalog = DatasetCatalog(Path(folder))
            dataset = catalog.publish(normalize_history(INSTRUMENT, 60_000, [
                dict(candle(0), availableTimeMs=180_000), candle(60_000), candle(120_000), candle(180_000),
            ]), {})
            replay = prepare_timeline(catalog, dataset, 0, 3)
            self.assertEqual(replay["datasetId"], dataset)
            self.assertTrue(replay["more"])
            self.assertEqual([(row["kind"], row["atMs"]) for row in replay["events"]], [
                ("open", 0), ("open", 60_000), ("close", 120_000), ("open", 120_000),
                ("close", 180_000), ("close", 180_000),
            ])
            self.assertEqual(set(replay["events"][0]), {"kind", "atMs", "price"})
            self.assertEqual(replay["events"][-2]["candle"]["openTimeMs"], 0)
            later = prepare_timeline(catalog, dataset, 120_000, 10)
            self.assertFalse(later["more"])
            self.assertEqual(later["events"][0]["atMs"], 120_000)
            with self.assertRaisesRegex(ValueError, "complete candle"):
                prepare_timeline(catalog, dataset, 999_999, 10)
