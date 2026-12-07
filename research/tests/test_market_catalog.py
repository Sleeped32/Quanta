from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock

from quanta_research.market_catalog import DatasetCatalog
from quanta_research.market_normalize import normalize_history
from quanta_research.market_parquet import CandleFile
from test_market_quality import INSTRUMENT, candle


class CatalogTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.store = DatasetCatalog(self.root)
        self.history = normalize_history(INSTRUMENT, 60000, [candle(0), candle(0)])
        self.params = {"provider": "fixture", "adapterVersion": 1}

    def test_concurrent_publish_and_version_reopen(self):
        with ThreadPoolExecutor(max_workers=2) as pool:
            keys = list(pool.map(lambda _: self.store.publish(self.history, self.params), range(2)))
        self.assertEqual(keys[0], keys[1])
        extended = normalize_history(INSTRUMENT, 60000, [candle(0), candle(60000)])
        child = self.store.publish(extended, self.params, parent=keys[0])
        self.assertNotEqual(child, keys[0])
        reopened = DatasetCatalog(self.root)
        for key, expected in [(keys[0], self.history), (child, extended)]:
            manifest, path = reopened.resolve(key)
            with CandleFile(path) as source:
                self.assertEqual(tuple(source.candles()), expected.candles)
            self.assertEqual(manifest["quality"]["rows"], expected.quality.rows)
        self.assertEqual(reopened.resolve(child)[0]["parent"], keys[0])
        self.assertEqual(reopened.resolve(keys[0])[0]["quality"]["issues"][0]["kind"], "duplicate")

    def test_cancellation_bad_parent_and_corruption(self):
        key = self.store.publish(self.history, self.params)
        cancel = Mock(side_effect=[None, None, InterruptedError()])
        with self.assertRaises(InterruptedError):
            self.store.publish(self.history, {}, check_cancelled=cancel)
        self.assertEqual(cancel.call_count, 3)
        with self.assertRaisesRegex(ValueError, "parent"):
            self.store.publish(self.history, {}, parent="missing")
        _, path = self.store.resolve(key)
        path.write_bytes(b"corrupted")
        with self.assertRaisesRegex(ValueError, "checksum"):
            self.store.resolve(key)
