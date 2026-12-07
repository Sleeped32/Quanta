from dataclasses import replace
from decimal import Decimal
from fractions import Fraction
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from quanta_research.backtest_worker import reopen_result, run
from quanta_research.experiment import Experiment
from quanta_research.market_catalog import DatasetCatalog
from quanta_research.market_normalize import normalize_history
from quanta_research.result_summary import summary, trade_detail, trade_page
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

    def test_holding_period_counts_elapsed_time_and_keeps_open_age_separate(self):
        rows = fills([
            ("buy", 2, 0), ("sell", 1, 1), ("sell", 1, 1),
            ("buy", 1, 0), ("sell", 1, -1), ("buy", 1, 0),
        ])
        times = (0, 2, 9, 12, 16, 20)
        stats = analyze_trades([replace(fill, at_ms=at) for fill, at in zip(rows, times, strict=True)], 31)
        self.assertEqual([trade.duration_ms for trade in stats.closed], [9, 4])
        periods = stats.holding_periods
        self.assertEqual(periods.mean_ms, Fraction(13, 2))
        self.assertEqual(periods.median_ms, Fraction(13, 2))
        self.assertEqual((periods.shortest_ms, periods.longest_ms), (4, 9))
        self.assertEqual(periods.open_age_ms, 11)
        self.assertIsNone(analyze_trades(rows[-1:]).holding_periods.open_age_ms)
        self.assertIsNone(analyze_trades([]).holding_periods.mean_ms)

    def test_empty_and_one_sided_statistics(self):
        empty = analyze_trades([])
        self.assertIsNone(empty.expectancy)
        self.assertIsNone(empty.profit_factor)
        self.assertFalse(empty.open_position)
        winner = analyze_trades(fills([("buy", 1, 0), ("sell", 1, 2)]))
        self.assertEqual(winner.average_win, 2)
        self.assertIsNone(winner.average_loss)
        self.assertIsNone(winner.profit_factor)

    def test_streaks_break_on_flat_outcomes_and_keep_the_earliest_tie(self):
        pnl = (2, 3, 0, 4, 5, -1, -2, -3, 0, -2)
        ledger = fills([fill for amount in pnl for fill in (("buy", 1, 0), ("sell", 1, amount))])
        stats = analyze_trades(ledger)
        self.assertEqual(stats.longest_win.count, 2)
        self.assertEqual((stats.longest_win.first_exit_order_id, stats.longest_win.last_exit_order_id), (2, 4))
        self.assertEqual(stats.longest_loss.count, 3)
        self.assertEqual((stats.latest_streak.outcome, stats.latest_streak.count), ("loss", 1))
        self.assertIsNone(analyze_trades(ledger[:6]).latest_streak)
        self.assertIsNone(analyze_trades([]).longest_win)

    def test_replay_projects_closed_trade_counts_without_counting_open_inventory(self):
        prices = ("1", "1", "2", "2", "3", "4")
        rows = [dict(candle(i * 60000), open=p, high="20", low="0.50", close=p) for i, p in enumerate(prices)]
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
            page = trade_page(root, result_id, 1)
            detail = trade_detail(root, result_id, 0, 1)
            with self.assertRaises(ValueError):
                trade_detail(root, result_id, 2, 0)
        self.assertEqual(result["metrics"]["closed_trade_count"], 2)
        self.assertEqual(Decimal(result["metrics"]["trade_expectancy"]), Decimal("0.96"))
        self.assertEqual(result["metrics"]["trade_win_rate"], [1, 1])
        self.assertEqual(view["tradeStatistics"]["wins"], 2)
        self.assertTrue(view["tradeStatistics"]["open_position"])
        self.assertEqual(result["metrics"]["mean_holding_period_ms"], [60000, 1])
        self.assertEqual(result["metrics"]["open_position_age_ms"], 60000)
        self.assertEqual(result["tradeStatistics"]["closed"][0]["duration_ms"], 60000)
        self.assertEqual(view["metrics"]["median_holding_period_ms"], [60000, 1])
        self.assertEqual(result["metrics"]["maximum_favorable_excursion"], "0.97")
        self.assertEqual(result["metrics"]["maximum_adverse_excursion"], "-0.02")
        first_excursion = result["tradeExcursions"]["closed"][0]
        self.assertEqual((first_excursion["entry_order_id"], first_excursion["exit_order_id"]), (1, 2))
        self.assertEqual((first_excursion["favorable_ms"], first_excursion["adverse_ms"]), (120000, 60000))
        self.assertEqual(first_excursion["samples"], 3)
        self.assertEqual(view["tradeExcursions"]["open"]["adverse"], "-0.04")
        self.assertEqual(view["metrics"]["longest_winning_streak"], 2)
        self.assertEqual(view["metrics"]["longest_losing_streak"], 0)
        self.assertEqual(view["tradeStreaks"]["latest"]["count"], 2)
        self.assertEqual(view["metrics"]["buy_execution_fees"], "0.07")
        self.assertEqual(view["metrics"]["sell_execution_fees"], "0.05")
        self.assertEqual(view["metrics"]["total_execution_cost"], "0.12")
        self.assertEqual(view["metrics"]["invested_duration_ms"], 180000)
        self.assertEqual(view["metrics"]["time_in_market"], [1, 2])
        self.assertEqual(view["metrics"]["exposure_mark_count"], 6)
        self.assertEqual(view["metrics"]["largest_winning_trade_share"], [97, 192])
        self.assertEqual(view["metrics"]["top_five_winning_trades_share"], [1, 1])
        self.assertEqual(view["profitConcentration"]["positivePnl"], "1.92")
        self.assertEqual([trade["exit_order_id"] for trade in view["profitConcentration"]["largest"]], [2, 4])
        self.assertEqual((page["total"], page["rows"][0]["index"], page["rows"][0]["exit_order_id"]), (2, 1, 4))
        self.assertEqual((detail["fillCount"], detail["fills"][0]["order_id"]), (2, 2))
        self.assertEqual(detail["trade"]["excursion"]["favorable"], "0.97")
