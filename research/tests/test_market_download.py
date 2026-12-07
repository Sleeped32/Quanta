from contextlib import closing
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock

from quanta_research.market_catalog import DatasetCatalog
from quanta_research.market_download import download_history
from quanta_research.market_parquet import CandleFile
from quanta_research.market_provider import Capabilities, HistoryRequest
from test_market_quality import INSTRUMENT, candle


class Pages:
    capabilities = Capabilities("fixture", (60000,), 2)

    def instrument(self, venue, instrument_id):
        return INSTRUMENT

    def candles(self, request):
        for i in (1, 4, 5):
            row = candle(i*60000)
            if request.start_ms <= row["openTimeMs"] and row["closeTimeMs"] <= min(
                    request.end_ms, request.as_of_ms):
                yield row


class DownloadTests(unittest.TestCase):
    def setUp(self):
        self.store = DatasetCatalog(Path(self.enterContext(TemporaryDirectory())))
        self.request = HistoryRequest("binance", "BTCUSDT", 60000, 1, 400000, 360000)

    def test_empty_middle_page_and_unaligned_start(self):
        key = download_history(self.store, Pages(), self.request)
        manifest, path = self.store.resolve(key)
        self.assertEqual(manifest["acquisition"]["pages"], 3)
        self.assertEqual(manifest["quality"]["gaps"], [[120000, 240000]])
        with CandleFile(path) as f:
            self.assertEqual([r["openTimeMs"] for r in f.candles()], [60000, 240000, 300000])

    def test_cancel_and_page_failure_leave_catalog_empty(self):
        cancel = Mock(side_effect=[None, InterruptedError()])
        with self.assertRaises(InterruptedError):
            download_history(self.store, Pages(), self.request, check_cancelled=cancel)
        provider = Pages()
        provider.candles = Mock(side_effect=[[candle(60000)], OSError("page failed")])
        with self.assertRaises(OSError):
            download_history(self.store, provider, self.request)
        with closing(sqlite3.connect(self.store.database)) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM datasets").fetchone(), (0,))
