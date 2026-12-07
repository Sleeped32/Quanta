from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock

from quanta_research.market_catalog import DatasetCatalog
from quanta_research.market_download import download_history, extend_history
from quanta_research.market_parquet import CandleFile
from quanta_research.market_provider import HistoryRequest
from test_market_download import Pages


class ExtensionTests(unittest.TestCase):
    def setUp(self):
        self.store = DatasetCatalog(Path(self.enterContext(TemporaryDirectory())))
        self.parent = download_history(self.store, Pages(),
                                      HistoryRequest("binance", "BTCUSDT", 60000, 1, 130000, 130000))

    def test_append_replay_and_empty_update(self):
        provider = Pages()
        provider.candles = Mock(wraps=provider.candles)
        key = extend_history(self.store, self.parent, provider, 360000, 360000)
        self.assertEqual(provider.candles.call_args_list[0].args[0].start_ms, 120000)
        self.assertEqual(extend_history(self.store, self.parent, Pages(), 360000, 360000), key)
        self.assertEqual(extend_history(self.store, key, Pages(), 480000, 480000), key)
        old, path = self.store.resolve(self.parent)
        with CandleFile(path) as source:
            original = list(source.candles())
        new, path = self.store.resolve(key)
        with CandleFile(path) as source:
            combined = list(source.candles())
        self.assertEqual(len(original), 1)
        self.assertEqual(combined[:1], original)
        self.assertEqual(new["parent"], self.parent)
        self.assertEqual(new["quality"]["gaps"], [[120000, 240000]])
        self.assertEqual((old["rowCount"], new["rowCount"]), (1, 3))

    def test_failure_and_cancellation_preserve_parent(self):
        before = self.store.resolve(self.parent)
        provider = Pages()
        provider.candles = Mock(side_effect=OSError("offline"))
        with self.assertRaises(OSError):
            extend_history(self.store, self.parent, provider, 360000, 360000)
        with self.assertRaises(InterruptedError):
            extend_history(self.store, self.parent, Pages(), 360000, 360000,
                           check_cancelled=Mock(side_effect=[None, None, InterruptedError()]))
        self.assertEqual(self.store.resolve(self.parent), before)
