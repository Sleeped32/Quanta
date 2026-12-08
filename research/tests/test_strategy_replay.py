import unittest

from quanta_research.strategy_replay import simulate_strategy_replay
from test_market_quality import INSTRUMENT, candle


def opened(at_ms, price):
    return {"kind": "open", "atMs": at_ms, "price": price}


def closed(at_ms, source_ms, price):
    return {"kind": "close", "atMs": at_ms, "candle": dict(candle(source_ms), close=price)}


class StrategyReplayTests(unittest.TestCase):
    def test_signal_and_fill_follow_separate_observed_events(self):
        events = [opened(0, "100"), closed(60_000, 0, "110"), opened(60_000, "125")]
        strategy = {"id": "buy-hold", "name": "Buy and hold"}
        before = simulate_strategy_replay(INSTRUMENT, 60_000, events[:1], strategy, False)
        self.assertIsNone(before["decision"])
        pending = simulate_strategy_replay(INSTRUMENT, 60_000, events[:2], strategy, False)
        self.assertEqual(pending["decision"], {
            "position": 2, "atMs": 60_000, "action": "buy", "reason": "strategy_signal",
        })
        self.assertEqual(pending["account"]["orders"][0]["status"], "pending")
        self.assertEqual(pending["account"]["fills"], [])
        settled = simulate_strategy_replay(INSTRUMENT, 60_000, events, strategy, False)
        self.assertEqual(settled["account"]["fills"][0]["price"], "125")
        self.assertEqual(settled["account"]["quantity"], "80")
        self.assertEqual(settled["account"]["cash"], "0")

    def test_gap_cancels_expected_fill_and_delayed_close_does_not_signal(self):
        events = [opened(0, "100"), closed(60_000, 0, "110"), opened(120_000, "150"),
                  closed(180_000, 120_000, "160"), closed(240_000, 60_000, "101")]
        report = simulate_strategy_replay(
            INSTRUMENT, 60_000, events, {"id": "buy-hold", "name": "Buy and hold"}, True,
        )
        self.assertEqual(report["decision"]["reason"], "late_observation")
        self.assertEqual(report["account"]["orders"][0]["reason"], "missing_open")
        self.assertEqual(report["account"]["fills"], [])

    def test_published_graph_uses_available_closes_and_reference_sizing(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory

        from quanta_research.strategy_replay import resolve_replay_strategy
        from quanta_research.strategy_store import StrategyStore

        with TemporaryDirectory() as folder:
            root = Path(folder)
            definition = {
                "schema": 1, "id": "replay-threshold", "timeframe": "1m",
                "allocation": {"quantity_atoms": 200_000_000},
                "nodes": [
                    {"id": "close", "op": "close", "version": 1},
                    {"id": "threshold", "op": "constant", "version": 1, "value": 10_500_000_000},
                    {"id": "entry", "op": "gt", "version": 1, "left": "close", "right": "threshold"},
                    {"id": "exit", "op": "lt", "version": 1, "left": "close", "right": "threshold"},
                ],
                "entry": "entry", "exit": "exit",
            }
            store = StrategyStore(root)
            revision = store.publish("structured", {"definition": definition})
            store.save_draft("structured", {"definition": {"id": "edited-draft"}})
            with self.assertRaisesRegex(ValueError, "one-minute"):
                resolve_replay_strategy(root, revision["id"], 300_000)
            strategy = resolve_replay_strategy(root, revision["id"], 60_000)
            events = [
                opened(0, "105"), closed(60_000, 0, "110"), opened(60_000, "120"),
                closed(120_000, 60_000, "100"), opened(120_000, "95"),
            ]
            entry = simulate_strategy_replay(INSTRUMENT, 60_000, events, strategy, True, signal_after=0)
            self.assertEqual((entry["position"], entry["decision"]["action"]), (2, "buy"))
            exit_signal = simulate_strategy_replay(INSTRUMENT, 60_000, events, strategy, True, signal_after=2)
            self.assertEqual((exit_signal["position"], exit_signal["decision"]["action"]), (4, "sell"))
            self.assertEqual(exit_signal["account"]["orders"][-1]["status"], "pending")
            report = simulate_strategy_replay(INSTRUMENT, 60_000, events, strategy, True)
            self.assertEqual(report["decision"]["action"], "sell")
            self.assertEqual([fill["price"] for fill in report["account"]["fills"]], ["120", "95"])
            self.assertEqual(report["account"]["cash"], "9950")
            self.assertEqual(report["account"]["quantity"], "0")

    def test_signal_step_stops_before_a_same_timestamp_open(self):
        events = [opened(0, "100"), closed(60_000, 0, "110"), opened(60_000, "125"),
                  closed(120_000, 60_000, "111")]
        strategy = {"id": "buy-hold", "name": "Buy and hold"}
        first = simulate_strategy_replay(INSTRUMENT, 60_000, events, strategy, True, signal_after=0)
        self.assertEqual(first["position"], 2)
        self.assertEqual(first["decision"]["action"], "buy")
        self.assertEqual(first["account"]["orders"][0]["status"], "pending")
        self.assertEqual(first["account"]["fills"], [])
        exhausted = simulate_strategy_replay(INSTRUMENT, 60_000, events, strategy, True, signal_after=2)
        self.assertEqual(exhausted["position"], 4)
        self.assertEqual(exhausted["decision"]["action"], "hold")
        self.assertEqual(exhausted["account"]["fills"][0]["price"], "125")
