from fractions import Fraction
import unittest

from quanta_research.trade_excursions import TradeExcursionTracker


class TradeExcursionTests(unittest.TestCase):
    def test_observes_position_pnl_at_fills_and_fresh_closes(self):
        tracker = TradeExcursionTracker()
        tracker.settle(1, 10, Fraction(100), Fraction(99), position_open=True)
        tracker.observe_close(12, 9, Fraction(70))
        tracker.observe_close(20, 20, Fraction(106))
        tracker.settle(2, 22, Fraction(0), Fraction(103), position_open=True)
        tracker.observe_close(30, 29, Fraction(96))
        tracker.settle(3, 40, Fraction(0), Fraction(102), position_open=False)
        tracker.settle(4, 50, Fraction(102), Fraction(101), position_open=True)
        tracker.observe_close(60, 60, Fraction(130))
        result = tracker.summarize()
        self.assertEqual(len(result.closed), 1)
        trade = result.closed[0]
        self.assertEqual((trade.entry_order_id, trade.exit_order_id), (1, 3))
        self.assertEqual((trade.favorable, trade.favorable_ms), (6, 20))
        self.assertEqual((trade.adverse, trade.adverse_ms), (-4, 30))
        self.assertEqual(trade.samples, 5)
        self.assertEqual(result.open_position.favorable, 28)
        self.assertEqual(result.maximum_favorable, 6)
        self.assertEqual(result.maximum_adverse, -4)

    def test_empty_and_one_sided_excursions(self):
        tracker = TradeExcursionTracker()
        self.assertIsNone(tracker.summarize().maximum_favorable)
        tracker.settle(1, 10, Fraction(100), Fraction(100), position_open=True)
        tracker.settle(2, 20, Fraction(0), Fraction(105), position_open=False)
        result = tracker.summarize()
        self.assertEqual(result.maximum_favorable, 5)
        self.assertEqual(result.maximum_adverse, 0)
        self.assertIsNone(result.open_position)
