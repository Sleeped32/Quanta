from decimal import Decimal
from fractions import Fraction
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from quanta_research.backtest_worker import reopen_result, run
from quanta_research.experiment import Experiment
from quanta_research.market_catalog import DatasetCatalog
from quanta_research.market_normalize import normalize_history
from quanta_research.result_summary import summary
from quanta_research.spot_execution import Fill
from quanta_research.trade_statistics import analyze_trades

from test_market_quality import INSTRUMENT, candle


def fills(rows):
    return [
        Fill(i + 1, i * 60000, side, Fraction(1), Fraction(1), Fraction(quantity),
             Fraction(quantity), Fraction(0), Fraction(0), Fraction(pnl))
        for i, (side, quantity, pnl) in enumerate(rows)
    ]


class TradeStatisticsTests(unittest.TestCase):
    def test_scaled_trade_round_trips_and_open_inventory(self):
        ledger = fills([
            ("buy", 2, 0), ("sell", 1, 4), ("buy", 1, 0), ("sell", 2, 2),
            ("buy", 1, 0), ("sell", 1, -2), ("buy", 1, 0), ("sell", 1, 0),
            ("buy", 2, 0), ("sell", 1, 9),
        ])
        stats = analyze_trades(ledger)
        self.assertEqual([trade.net_pnl for trade in stats.closed], [6, -2, 0])
        self.assertEqual(stats.closed[0].order_ids, (1, 2, 3, 4))
        self.assertEqual((stats.wins, stats.losses, stats.flat), (1, 1, 1))
        self.assertEqual(stats.win_rate, Fraction(1, 3))
        self.assertEqual(stats.profit_factor, 3)
        self.assertEqual(stats.expectancy, Decimal("1.333333333333"))
        self.assertTrue(stats.open_position)

    def test_empty_and_one_sided_statistics(self):
        empty = analyze_trades([])
        self.assertIsNone(empty.expectancy)
        self.assertIsNone(empty.profit_factor)
        self.assertFalse(empty.open_position)
        winner = analyze_trades(fills([("buy", 1, 0), ("sell", 1, 2)]))
        self.assertEqual(winner.average_win, 2)
        self.assertIsNone(winner.average_loss)
        self.assertIsNone(winner.profit_factor)

    def test_replay_projects_closed_trade_counts_without_counting_open_inventory(self):
        prices = ("1", "1", "2", "2", "3", "4")
        rows = [dict(candle(i * 60000), open=p, high=p, low=p, close=p) for i, p in enumerate(prices)]
        definition = {"schema": 1, "id": "trade-stats", "timeframe": "1m", "entry": "yes", "exit": "yes",
                      "allocation": {"quantity_atoms": 100000000}, "nodes": [
                          {"id": "price", "op": "close", "version": 1},
                          {"id": "yes", "op": "ge", "version": 1, "left": "price", "right": "price"},
                      ]}
        with TemporaryDirectory() as folder:
            root = Path(folder)
            key = DatasetCatalog(root).publish(normalize_history(INSTRUMENT, 60000, rows), {})
            result_id = run(root, root, Experiment(key, "10", fee_bps=100, strategy="structured", definition=definition))
            result = reopen_result(root / "experiments", result_id)
            view = summary(root, result_id)
        self.assertEqual(result["metrics"]["closed_trade_count"], 2)
        self.assertEqual(Decimal(result["metrics"]["trade_expectancy"]), Decimal("0.96"))
        self.assertEqual(result["metrics"]["trade_win_rate"], [1, 1])
        self.assertEqual(view["tradeStatistics"]["wins"], 2)
        self.assertTrue(view["tradeStatistics"]["open_position"])
