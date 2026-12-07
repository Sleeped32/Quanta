import unittest

from quanta_research.market_quality import audit_sequence

INSTRUMENT = dict(version=1, kind="instrument", marketType="spot", instrumentId="BTCUSDT",
                  venue="binance", baseAsset="BTC", quoteAsset="USDT", priceTick="0.01",
                  quantityStep="0.00001")


def candle(t, complete=True):
    return dict(version=1, kind="candle", instrumentId="BTCUSDT", venue="binance",
                provider="fixture", sourceSnapshotId="sample", timeframeMs=60000,
                openTimeMs=t, closeTimeMs=t+60000, availableTimeMs=t+60000 if complete else None,
                complete=complete, open="1", high="1", low="1", close="1", volume="0")


class SequenceTests(unittest.TestCase):
    def test_combined_faults(self):
        records = [candle(0), candle(240000), candle(60000), candle(0), candle(300000, False),
                   dict(candle(120000), venue="other")]
        report = audit_sequence(INSTRUMENT, 60000, iter(records))
        self.assertEqual((report.rows, report.unique_opens), (6, 4))
        self.assertEqual([(i.kind, i.row) for i in report.issues], [
            ("out_of_order", 2), ("duplicate", 3), ("out_of_order", 3),
            ("incomplete", 4), ("invalid", 5)])
        self.assertEqual(report.gaps, ((120000, 240000),))

    def test_empty_and_contiguous(self):
        for records in ([], [candle(60000), candle(120000)]):
            report = audit_sequence(INSTRUMENT, 60000, records)
            self.assertEqual((report.gaps, report.issues), ((), ()))
