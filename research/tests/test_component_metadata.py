import json
from pathlib import Path
import unittest

from quanta_research.structured_strategy import FIELDS, compile_strategy, component_catalog

FIXTURE = Path(__file__).resolve().parents[2] / "tests/reference/spot-strategy-v1.json"


class ComponentMetadataTests(unittest.TestCase):
    def test_built_in_catalogue_contains_explanations_and_correct_semantic_details(self):
        catalog = {item["id"]: item for item in component_catalog()}
        self.assertEqual(set(catalog), set(FIELDS))
        for item in catalog.values():
            self.assertTrue(all(item["metadata"][name] for name in
                                ("title", "summary", "behavior", "example", "limitations")))
        self.assertIn("prior", catalog["cross_above"]["metadata"]["behavior"])
        self.assertIn("changes", catalog["rsi"]["metadata"]["limitations"])
        first = catalog["sma"]["metadata"]["title"]
        catalog["sma"]["metadata"]["title"] = "changed"
        self.assertEqual(next(item for item in component_catalog() if item["id"] == "sma")["metadata"]["title"], first)

    def test_python_metadata_is_bounded_and_pinned_when_declared(self):
        metadata = dict(title="Return price", summary="Reads the latest price.", behavior="Returns the last input value.",
                        example="A price of 10 yields 10.", limitations="Missing values yield no result.")
        declaration = dict(id="project-price", version=1, warmup_bars=1, inputs={"price": "number"},
                           output="number", parameters={}, metadata=metadata,
                           source_sha256="a" * 64, dependencies_sha256="b" * 64)
        definition = json.loads(FIXTURE.read_text())
        definition["python_components"] = [declaration]
        definition["nodes"].append(dict(id="derived", op="project-price", version=1, price="close"))
        revision = compile_strategy(definition).revision
        custom = next(item for item in component_catalog([declaration]) if item["id"] == "project-price")
        self.assertEqual(custom["metadata"], metadata)
        metadata["summary"] = "Reports the most recent price."
        self.assertNotEqual(compile_strategy(definition).revision, revision)
        for invalid in ("", "x" * 1500, False):
            metadata["summary"] = invalid
            with self.assertRaisesRegex(ValueError, "metadata"):
                compile_strategy(definition)
