from hashlib import sha256
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from quanta_research.experiment import Experiment, run_experiment
from quanta_research.isolated_python import ApprovedPython
from quanta_research.market_catalog import DatasetCatalog
from quanta_research.market_normalize import normalize_history
from quanta_research.strategy_store import StrategyStore
from quanta_research.structured_strategy import compile_strategy
from quanta_research.studio_bridge import respond

from test_market_quality import INSTRUMENT, candle

FIXTURE = Path(__file__).resolve().parents[2] / "tests/reference/spot-strategy-v1.json"


class ComponentVersionTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.store = StrategyStore(self.root)
        self.declaration = dict(id="offset", version=1, inputs={"price": "number"}, output="number",
                                parameters={}, warmup_bars=1)
        self.source = "def evaluate(inputs, parameters): return inputs['price'][-1] + 1\n"

    def test_distinct_versions_are_create_only_and_discoverable(self):
        first = self.store.publish_component(self.declaration, self.source)
        self.assertEqual(self.store.publish_component(self.declaration, self.source), first)
        with self.assertRaisesRegex(ValueError, "already published"):
            self.store.publish_component(self.declaration, self.source + "# changed\n")
        second = self.store.publish_component({**self.declaration, "version": 2}, self.source.replace("+ 1", "+ 2"))
        self.assertNotEqual(first["id"], second["id"])
        self.assertEqual(self.store.resolve_component("offset", 1)["source"], self.source)
        self.assertEqual(first["definition"]["source_sha256"], sha256(self.source.encode()).hexdigest())
        listing = respond({"op": "list_component_versions", "offset": 0}, self.root)["components"]
        self.assertEqual({item["definition"]["version"] for item in listing}, {1, 2})
        self.assertTrue(all("source" not in item for item in listing))
        with self.assertRaises(ValueError):
            self.store.publish_component({**self.declaration, "id": "close"}, self.source)
        with self.assertRaisesRegex(ValueError, "evaluate"):
            self.store.publish_component(self.declaration, "def on_close(context): return None")

    def test_graph_can_pin_two_versions_and_remains_order_independent(self):
        first = self.store.publish_component(self.declaration, self.source)
        second = self.store.publish_component({**self.declaration, "version": 2}, self.source.replace("+ 1", "+ 2"))
        definition = json.loads(FIXTURE.read_text())
        definition["python_components"] = [first["definition"], second["definition"]]
        definition["nodes"] += [
            {"id": "small", "op": "offset", "version": 1, "price": "close"},
            {"id": "large", "op": "offset", "version": 2, "price": "small"},
        ]
        plan = compile_strategy(definition)
        definition["python_components"].reverse()
        self.assertEqual(compile_strategy(definition), plan)
        self.assertEqual([node.component.version for node in plan.nodes if node.component], [1, 2])
        self.assertEqual(len([item for item in respond({"op": "catalog", "python_components": definition["python_components"]})
                              if item["id"] == "offset"]), 2)
        definition["python_components"].pop()
        with self.assertRaisesRegex(ValueError, "version"):
            compile_strategy(definition)

    @unittest.skipUnless(os.environ.get("QUANTA_TEST_ISOLATION") == "1", "opt-in Linux sandbox integration")
    def test_each_node_executes_the_source_of_its_pinned_version(self):
        worker = ApprovedPython(self.root)
        declarations = []
        for number in (1, 2):
            source = self.source.replace("+ 1", f"+ {number}")
            version = self.store.publish_component({**self.declaration, "version": number}, source)
            declarations.append(version["definition"])
            path = self.root / f"reviewed-{number}.py"
            path.write_text(source)
            worker.approve(path, version["definition"]["source_sha256"])
        definition = {
            "schema": 1, "id": "component-versions", "timeframe": "1m",
            "allocation": {"quantity_atoms": 100000000}, "entry": "trigger", "exit": "trigger",
            "python_components": declarations,
            "nodes": [
                {"id": "price", "op": "close", "version": 1},
                {"id": "small", "op": "offset", "version": 1, "price": "price"},
                {"id": "large", "op": "offset", "version": 2, "price": "small"},
                {"id": "limit", "op": "constant", "version": 1, "value": 100000002},
                {"id": "trigger", "op": "gt", "version": 1, "left": "large", "right": "limit"},
            ],
        }
        catalog = DatasetCatalog(self.root)
        key = catalog.publish(normalize_history(INSTRUMENT, 60000, [candle(0), candle(60000)]), {})
        config = Experiment(key, "10", strategy="structured", definition=definition)
        result = run_experiment(catalog, config, python_worker=worker)
        self.assertEqual(result["decisions"][0]["action"], "buy")
        self.assertEqual(result["fills"][0]["quantity"], "1")
