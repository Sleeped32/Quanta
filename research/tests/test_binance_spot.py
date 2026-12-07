import json
import unittest
from unittest.mock import patch

from quanta_research.binance_spot import BinanceSpotProvider
from quanta_research.market_provider import HistoryRequest, read_history


class BinanceTests(unittest.TestCase):
    def setUp(self):
        self.provider = BinanceSpotProvider()
        self.request = HistoryRequest("binance", "BTCUSDT", 60000, 1, 240000, 220000)
        self.metadata = json.dumps({"symbols": [{
            "symbol": "BTCUSDT", "baseAsset": "BTC", "quoteAsset": "USDT",
            "isSpotTradingAllowed": True, "filters": [
                {"filterType": "PRICE_FILTER", "tickSize": "0.0100"},
                {"filterType": "LOT_SIZE", "stepSize": "0.00001000"},
            ],
        }]})
        self.row = [60000, "10.00", "10", "9.200", "9.20", "0.00", 119999, "0", 0, "0", "0", "0"]

    @patch("quanta_research.binance_spot._get")
    def test_clipped_read(self, get):
        get.side_effect = [self.metadata, b'{"serverTime":179999}', json.dumps([self.row]).encode()]
        result = read_history(self.provider, self.request)
        get.assert_called_with("klines", symbol="BTCUSDT", interval="1m",
                               startTime=60000, endTime=60000, limit=1)
        candle, = result.candles
        self.assertEqual((candle["availableTimeMs"], candle["close"], candle["volume"]),
                         (120000, "9.2", "0"))
        self.assertEqual(result.instrument["quantityStep"], "0.00001")

    @patch("quanta_research.binance_spot._get")
    def test_reject_invalid_row(self, get):
        self.row[6] += 1
        get.side_effect = [self.metadata, b'{"serverTime":240000}', json.dumps([self.row]).encode()]
        with self.assertRaisesRegex(ValueError, "timestamps"):
            read_history(self.provider, self.request)

    @patch("quanta_research.binance_spot._get")
    def test_no_closed_minute(self, get):
        get.side_effect = [self.metadata, b'{"serverTime":119999}']
        self.assertEqual(read_history(self.provider, self.request).candles, ())
