import unittest

from quanta_research.market_resample import resample_history
from test_market_quality import INSTRUMENT, candle


class ResampleTests(unittest.TestCase):
    def test_exact_aggregation_and_availability(self):
        rows = [dict(candle(0), high="11", low="0.1", close="4", availableTimeMs=160000,
                     volume="10000000000000000000000000001"),
                dict(candle(60000), open="4", high="5", low="0.2", close="3", volume="0.0001")]
        bar, = resample_history(INSTRUMENT, 60000, 120000, reversed(rows))
        self.assertEqual([bar[k] for k in ("open", "high", "low", "close", "volume")],
                         ["1", "11", "0.1", "3", "10000000000000000000000000001.0001"])
        self.assertEqual((bar["openTimeMs"], bar["closeTimeMs"], bar["availableTimeMs"]),
                         (0, 120000, 160000))
        self.assertEqual((bar,), resample_history(INSTRUMENT, 60000, 120000, rows))

    def test_partial_edges_gap_and_incomplete(self):
        rows = [candle(t*60000, t != 5) for t in (1, 2, 4, 5, 6, 7, 8)]
        bars = resample_history(INSTRUMENT, 60000, 120000, rows)
        self.assertEqual([b["openTimeMs"] for b in bars], [360000])

    def test_reject_off_grid_mixed_provider_and_invalid_target(self):
        for target, rows in [(100000, []), (120000, [candle(1)]),
                             (120000, [candle(0), dict(candle(60000), provider="other")])]:
            with self.assertRaises(ValueError):
                resample_history(INSTRUMENT, 60000, target, rows)
