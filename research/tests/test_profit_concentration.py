from fractions import Fraction
import unittest

from quanta_research.profit_concentration import analyze_concentration
from test_trade_statistics import fills
from quanta_research.trade_statistics import analyze_trades


class ProfitConcentrationTests(unittest.TestCase):
    def test_ranks_winners_and_keeps_earliest_ties(self):
        amounts = [10, -100, 10, 0, 5, 5, 1, 1, 1, 1, 1, 1, 1]
        rows = [fill for amount in amounts for fill in (("buy", 1, 0), ("sell", 1, amount))]
        trades = analyze_trades(fills(rows + [("buy", 2, 0), ("sell", 1, 99)]))
        result = analyze_concentration(trades)
        self.assertEqual(result.winner_count, 11)
        self.assertEqual(result.positive_pnl, 37)
        self.assertEqual(result.largest_share, Fraction(10, 37))
        self.assertEqual(result.top_five_share, Fraction(31, 37))
        self.assertEqual(result.top_decile_count, 2)
        self.assertEqual(result.top_decile_share, Fraction(20, 37))
        self.assertEqual([trade.exit_order_id for trade in result.largest], [2, 6, 10, 12, 14])

    def test_absence_of_winners_has_no_concentration(self):
        result = analyze_concentration(analyze_trades(fills([("buy", 1, 0), ("sell", 1, -3)])))
        self.assertEqual(result.positive_pnl, 0)
        self.assertIsNone(result.largest_share)
        self.assertIsNone(result.top_five_share)
        self.assertIsNone(result.top_decile_share)
        self.assertEqual(result.largest, ())
