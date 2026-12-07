import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from quanta_research.backtest_worker import reopen_result, run
from quanta_research.experiment import Experiment
from quanta_research.isolated_python import ApprovedPython
from quanta_research.market_catalog import DatasetCatalog
from quanta_research.market_normalize import normalize_history
from quanta_research.simulation_clock import CloseEvent, market_events
from quanta_research.strategy_store import StrategyStore
from quanta_research.strategy_templates import clone_template, template_catalog
from quanta_research.structured_strategy import StructuredEvaluator, batch_columns, compile_strategy

from test_market_quality import INSTRUMENT, candle


class StrategyTemplatesTests(unittest.TestCase):
    def test_templates_compile_and_hold_on_the_flat_fixture(self):
        expected = {
            "sma-crossover": 7, "rsi-reversion": 15, "bollinger-reversion": 20,
            "donchian-breakout": 21, "macd-momentum": 35,
        }
        catalog = {item["id"]: item for item in template_catalog()}
        self.assertEqual({name: item["warmup"] for name, item in catalog.items()}, expected)
        events = market_events(INSTRUMENT, 60000, [candle(index * 60000) for index in range(40)])
        for name, warmup in expected.items():
            with self.subTest(name=name):
                draft = clone_template(name, "flat-fixture")
                plan = compile_strategy(draft["definition"])
                evaluator = StructuredEvaluator(plan)
                outcomes = [evaluator.observe(event) for event in events if isinstance(event, CloseEvent)]
                stalled = outcomes[:warmup - 1]
                self.assertTrue(all(row[plan.entry] is None for row in stalled))
                self.assertTrue(all(row[plan.entry] is False and row[plan.exit] is False for row in outcomes[warmup - 1:]))

    def test_band_values_and_market_extremes_use_reference_integer_math(self):
        bollinger = clone_template("bollinger-reversion", "band-test")["definition"]
        for node in bollinger["nodes"]:
            if "period" in node:
                node["period"] = 2
        values = batch_columns(compile_strategy(bollinger), (3, 7))
        self.assertEqual(values["lower"], (None, 1))
        self.assertEqual(values["upper"], (None, 9))
        donchian = clone_template("donchian-breakout", "range-test")["definition"]
        for node in donchian["nodes"]:
            if node["op"] in ("rolling_high", "rolling_low"):
                node["period"] = 1
        rows = [dict(candle(0), high="5", low="0.50", close="2"),
                dict(candle(60000), high="7", low="1", close="6")]
        events = market_events(INSTRUMENT, 60000, normalize_history(INSTRUMENT, 60000, rows).candles)
        evaluator = StructuredEvaluator(compile_strategy(donchian))
        outputs = [evaluator.observe(event) for event in events if isinstance(event, CloseEvent)]
        self.assertEqual(outputs[1]["prior-high"], 500000000)
        self.assertTrue(outputs[1]["enter"])

    def test_cloning_detaches_user_edits_and_pins_template_origin(self):
        draft = clone_template("macd-momentum", "my-macd")
        draft["definition"]["nodes"][0]["id"] = "edited"
        self.assertNotEqual(clone_template("macd-momentum", "my-macd"), draft)
        self.assertEqual(draft["template_origin"], {"id": "macd-momentum", "version": 1})
        with TemporaryDirectory() as folder:
            store = StrategyStore(Path(folder))
            valid = clone_template("macd-momentum", "my-macd")
            store.save_draft("structured", valid)
            snapshot = store.publish("structured", store.load_draft("structured"))
            self.assertEqual(store.resolve(snapshot["id"])["template_origin"], valid["template_origin"])
        with self.assertRaises(ValueError):
            clone_template("macd-momentum", "invalid ID")

    @unittest.skipUnless(os.environ.get("QUANTA_TEST_ISOLATION") == "1", "opt-in Linux sandbox integration")
    def test_published_template_with_python_extension_replays_exactly(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            store = StrategyStore(root)
            draft = clone_template("donchian-breakout", "phase-four-acceptance")
            source = "def evaluate(inputs, parameters): return inputs['price'][-1]\n"
            extension = store.publish_component(
                dict(id="verified-close", version=1, inputs={"price": "number"}, parameters={},
                     output="number", warmup_bars=1), source,
            )["definition"]
            path = root / "reviewed.py"
            path.write_text(source)
            ApprovedPython(root).approve(path, extension["source_sha256"])
            definition = draft["definition"]
            definition["python_components"] = [extension]
            definition["nodes"].append({"id": "custom-close", "op": "verified-close", "version": 1, "price": "close"})
            for node in definition["nodes"]:
                if node["op"] in ("rolling_high", "rolling_low"):
                    node["period"] = 2
                if node["id"] == "enter":
                    node["left"] = "custom-close"
            revision = store.publish("structured", draft)
            candles = [dict(candle(n * 60000), open=price, close=price, high=price, low=price)
                       for n, price in enumerate(("1", "2", "3", "4", "2"))]
            dataset = DatasetCatalog(root).publish(normalize_history(INSTRUMENT, 60000, candles), {})
            config = Experiment(dataset, "10", strategy="structured", strategy_revision_id=revision["id"])
            first = run(root, root, config)
            self.assertEqual(run(root, root, config), first)
            result = reopen_result(root / "experiments", first)
            self.assertEqual(result["config"]["strategy_revision_id"], revision["id"])
            self.assertEqual(result["fills"][0]["price"], "4")
