import copy
import json
from pathlib import Path
import unittest

from quanta_research.engine_compatibility import check_compatibility
from quanta_research.experiment import Experiment, run_experiment
from quanta_research.structured_strategy import StructuredEvaluator, batch_columns, compile_strategy
from quanta_research.studio_bridge import respond

FIXTURE = Path(__file__).resolve().parents[2] / "tests/reference/spot-strategy-v1.json"


class PythonComponentTests(unittest.TestCase):
    def setUp(self):
        self.spec = json.loads(FIXTURE.read_text())
        self.component = {
            "id": "above-floor",
            "version": 2,
            "inputs": {"price": "number"},
            "output": "boolean",
            "parameters": {"floor": {"min": 0, "max": 100, "default": 10}},
            "warmup_bars": 2,
            "source_sha256": "a" * 64,
            "dependencies_sha256": "b" * 64,
        }
        self.spec["python_components"] = [self.component]
        self.node = {"id": "custom", "op": "above-floor", "version": 2, "price": "close", "floor": 30}
        self.spec["nodes"].append(self.node)
        self.spec["entry"] = "custom"

    def test_discovery_and_compilation_share_typed_metadata(self):
        catalog = respond({"op": "catalog", "python_components": [self.component]})
        metadata = next(item for item in catalog if item["id"] == "above-floor")
        self.assertEqual(metadata["inputs"], {"price": "number"})
        self.assertEqual(metadata["parameters"]["floor"], {"type": "integer", "min": 0, "max": 100, "default": 10})
        self.assertEqual(metadata["warmup_bars"], 2)
        self.assertEqual(metadata["runtime"], "python")
        plan = compile_strategy(self.spec)
        node = next(node for node in plan.nodes if node.name == "custom")
        self.assertEqual(node.arguments, (("floor", 30),))
        self.assertEqual(node.refs, ("close",))
        self.assertEqual(plan.entry, "custom")
        self.assertEqual(respond({"op": "validate", "definition": self.spec})["revision"], plan.revision)

    def test_source_dependencies_and_contract_pin_the_revision(self):
        baseline = compile_strategy(self.spec)
        self.spec["nodes"].reverse()
        self.assertEqual(compile_strategy(self.spec), baseline)
        for field, value in [("source_sha256", "c" * 64), ("dependencies_sha256", "d" * 64), ("warmup_bars", 3)]:
            changed = copy.deepcopy(self.spec)
            changed["python_components"][0][field] = value
            self.assertNotEqual(compile_strategy(changed).revision, baseline.revision)
        builtin = json.loads(FIXTURE.read_text())
        self.assertEqual(
            compile_strategy(builtin).revision,
            "ea12d7fc79e470dca58c340609c524f8cb0456d46d1a77ee8a3b96ef20e2b074",
        )

    def test_bad_arguments_versions_references_and_declarations_fail(self):
        for changes in ({"price": "enter"}, {"price": "absent"}, {"floor": True}, {"floor": 101},
                        {"version": 1}, {"unexpected": 10}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                compile_strategy({**self.spec, "nodes": [*self.spec["nodes"][:-1], {**self.node, **changes}]})
        for changes in ({"source_sha256": "../source.py"}, {"id": "close"}, {"warmup_bars": 0},
                        {"inputs": {"id": "number"}}, {"source": "raise AssertionError()"}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                compile_strategy({**self.spec, "python_components": [{**self.component, **changes}]})

    def test_custom_plan_fails_before_evaluation_or_data_access(self):
        plan = compile_strategy(self.spec)
        with self.assertRaisesRegex(ValueError, "approved.*isolat"):
            StructuredEvaluator(plan)
        with self.assertRaisesRegex(ValueError, "Python components"):
            batch_columns(plan, ())
        config = Experiment("a" * 64, "10", strategy="structured", definition=self.spec)
        with self.assertRaisesRegex(ValueError, "approved.*isolat"):
            run_experiment(None, config)
        config = Experiment("a" * 64, "10", strategy="structured", definition=self.spec, engine="fast")
        self.assertEqual(check_compatibility(Path("/unused-dataset"), config)["reason"], "python_component")
        with self.assertRaisesRegex(ValueError, "Python components"):
            run_experiment(None, config)
