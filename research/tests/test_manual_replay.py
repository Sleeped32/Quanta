import unittest

from quanta_research.manual_replay import simulate_manual_replay
from test_market_quality import INSTRUMENT


class ManualReplayTests(unittest.TestCase):
    def test_orders_settle_only_on_a_subsequent_observed_open(self):
        events = [
            {"kind": "open", "atMs": 0, "price": "100"},
            {"kind": "close", "atMs": 60_000, "candle": {"close": "110"}},
            {"kind": "open", "atMs": 60_000, "price": "120"},
            {"kind": "open", "atMs": 120_000, "price": "130"},
        ]
        buy = {"position": 1, "atMs": 0, "side": "buy", "quantity": "2"}
        pending = simulate_manual_replay(INSTRUMENT, events[:2], [buy], 60_000, False)
        self.assertEqual(pending["orders"][0]["status"], "pending")
        self.assertEqual(pending["cash"], "10000")
        sell = {"position": 3, "atMs": 60_000, "side": "sell", "quantity": "1"}
        round_trip = simulate_manual_replay(INSTRUMENT, events, [buy, sell], 120_000, True)
        self.assertEqual([fill["price"] for fill in round_trip["fills"]], ["120", "130"])
        self.assertEqual(round_trip["cash"], "9890")
        self.assertEqual(round_trip["quantity"], "1")
        self.assertEqual(round_trip["realized"], "10")
        self.assertEqual(round_trip["equity"], "10020")
        self.assertEqual(pending["costBasis"], "0")
        self.assertEqual(pending["marketValue"], "0")
        self.assertEqual(pending["unrealized"], "0")
        self.assertEqual(round_trip["costBasis"], "120")
        self.assertEqual(round_trip["marketValue"], "130")
        self.assertEqual(round_trip["unrealized"], "10")
        self.assertEqual(round_trip["fills"][1]["gross"], "130")
        self.assertEqual(round_trip["fills"][1]["reference"], "130")
        self.assertEqual(round_trip["fills"][1]["fee"], "0")
        self.assertEqual(round_trip["fills"][1]["realized"], "10")

    def test_pending_order_cancels_at_end_and_short_sale_is_rejected(self):
        events = [{"kind": "open", "atMs": 0, "price": "100"}]
        sell = {"position": 1, "atMs": 0, "side": "sell", "quantity": "1"}
        complete = simulate_manual_replay(INSTRUMENT, events, [sell], 60_000, True)
        self.assertEqual(complete["orders"][0]["reason"], "end_of_data")
        after = [*events, {"kind": "open", "atMs": 120_000, "price": "120"}]
        rejected = simulate_manual_replay(INSTRUMENT, after, [sell], 120_000, True)
        self.assertEqual(rejected["orders"][0]["status"], "rejected")
        self.assertEqual(rejected["quantity"], "0")
        with self.assertRaisesRegex(ValueError, "position"):
            simulate_manual_replay(INSTRUMENT, events, [dict(sell, position=2)], 60_000, False)
        with self.assertRaisesRegex(ValueError, "pending"):
            simulate_manual_replay(INSTRUMENT, events, [sell, sell], 60_000, False)
