import unittest

from quanta_research.market_normalize import normalize_history
from test_market_quality import INSTRUMENT, candle


class NormalizeTests(unittest.TestCase):
    def test_chronology_and_quality(self):
        first = dict(candle(0), close="001.000")
        rows = [candle(120000), first, first, candle(180000, False)]
        result = normalize_history(INSTRUMENT, 60000, rows)
        self.assertEqual([r["openTimeMs"] for r in result.candles], [0, 120000])
        self.assertEqual(result.candles[0]["close"], "1")
        self.assertEqual(first["close"], "001.000")
        self.assertEqual(result.quality.gaps, ((60000, 120000),))
        self.assertEqual({i.kind for i in result.quality.issues},
                         {"out_of_order", "duplicate", "incomplete"})

    def test_timestamp_units_and_delayed_availability(self):
        for unit, ticks in [("s", 1), ("ms", 1000), ("us", 1000000), ("ns", 1000000000)]:
            row = dict(candle(0), closeTimeMs=60*ticks-1, availableTimeMs=61*ticks)
            result = normalize_history(INSTRUMENT, 60000, [row], timestamp_unit=unit,
                                       inclusive_close=True)
            self.assertEqual(result.candles[0], dict(candle(0), availableTimeMs=61000))

    def test_reject_conflict_precision_and_wrong_instrument(self):
        for rows, unit in [([candle(0), dict(candle(0), volume="2")], "ms"),
                           ([dict(candle(0), openTimeMs=1)], "us"),
                           ([dict(candle(0), venue="other")], "ms")]:
            with self.assertRaisesRegex(ValueError, "Row"):
                normalize_history(INSTRUMENT, 60000, rows, timestamp_unit=unit)
