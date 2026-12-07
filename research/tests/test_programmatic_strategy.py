from decimal import Decimal
import unittest

from quanta_research.experiment import Experiment, run_experiment
from quanta_research.programmatic_strategy import compile_programmatic, decode_intent
from quanta_research.simulation_clock import CloseEvent
from quanta_research.strategy_runtime import MarketIntent, Portfolio, StrategyView
from quanta_research.studio_bridge import respond

from test_market_quality import candle


def closed(opened: int) -> CloseEvent:
    return CloseEvent(opened + 60000, candle(opened))


class ProgrammaticStrategyTests(unittest.TestCase):
    def setUp(self):
        self.spec = {
            "schema": 1,
            "id": "sample-program",
            "timeframe": "1m",
            "lookback_bars": 2,
            "source_sha256": "a" * 64,
            "dependencies_sha256": "b" * 64,
            "parameters": {"basis_points": {"min": 1, "max": 10000, "default": 25}},
        }
        self.portfolio = Portfolio(Decimal("100"), Decimal("0"))

    def test_discovery_resolves_parameters_and_pins_revision(self):
        plan = compile_programmatic(self.spec)
        self.assertEqual(plan, compile_programmatic({**self.spec, "values": {"basis_points": 25}}))
        self.assertNotEqual(plan.revision, compile_programmatic({**self.spec, "values": {"basis_points": 26}}).revision)
        for change in ({"source_sha256": "c" * 64}, {"dependencies_sha256": "c" * 64}, {"lookback_bars": 3}):
            self.assertNotEqual(plan.revision, compile_programmatic({**self.spec, **change}).revision)
        response = respond({"op": "validate_programmatic", "definition": self.spec})
        self.assertEqual(response["revision"], plan.revision)
        self.assertEqual(response["parameters"]["basis_points"]["default"], 25)
        self.assertEqual(response["values"], {"basis_points": 25})
        self.assertEqual(response["lookback_bars"], 2)

    def test_rejects_bad_overrides_and_incompatible_declarations(self):
        for change in ({"timeframe": "5m"}, {"lookback_bars": 513}, {"values": {"other": 1}},
                       {"values": {"basis_points": True}}, {"values": {"basis_points": 0}},
                       {"source_path": "/tmp/strategy.py"}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                compile_programmatic({**self.spec, **change})

    def test_grant_is_bounded_contiguous_and_available(self):
        plan = compile_programmatic(self.spec)
        one, two, three, distant = map(closed, (0, 60000, 120000, 240000))
        self.assertIsNone(plan.request(StrategyView(one, (one,), self.portfolio)))
        self.assertIsNone(plan.request(StrategyView(distant, (three, distant), self.portfolio)))
        with self.assertRaisesRegex(ValueError, "future"):
            plan.request(StrategyView(two, (one, two, three), self.portfolio))
        payload = plan.request(StrategyView(three, (one, two, three), self.portfolio))
        self.assertEqual([row["openTimeMs"] for row in payload["candles"]], [60000, 120000])
        self.assertEqual(payload["portfolio"], {"cash": "100", "quantity": "0"})
        self.assertEqual(payload["parameters"], {"basis_points": 25})
        payload["candles"][0]["close"] = "999"
        self.assertEqual(two.candle["close"], "1")
        self.assertNotIn("sourceSnapshotId", payload["candles"][0])

    def test_intents_use_the_existing_simulated_market_contract(self):
        self.assertIsNone(decode_intent(None))
        self.assertEqual(decode_intent({"side": "sell"}), MarketIntent("sell"))
        self.assertEqual(decode_intent({"side": "buy", "quantity_atoms": 125}), MarketIntent("buy", Decimal("0.00000125")))
        for value in (False, {}, {"side": "short"}, {"side": "buy", "quantity_atoms": True},
                      {"side": "buy", "quantity_atoms": 0}, {"side": "buy", "quantity_atoms": None},
                      {"side": "buy", "order_type": "limit"}):
            with self.subTest(value=value), self.assertRaises(ValueError):
                decode_intent(value)

    def test_production_experiment_fails_before_data_access(self):
        config = Experiment("a" * 64, "10", strategy="programmatic", definition=self.spec)
        with self.assertRaisesRegex(ValueError, "approved.*isolat"):
            run_experiment(None, config)
