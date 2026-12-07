import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from quanta_research.strategy_store import StrategyStore
from quanta_research.studio_bridge import respond

FIXTURE = Path(__file__).resolve().parents[2] / "tests/reference/spot-strategy-v1.json"


class StrategyLineageTests(unittest.TestCase):
    def setUp(self):
        scratch = TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        self.store = StrategyStore(self.root)
        self.definition = json.loads(FIXTURE.read_text())

    def test_branch_preserves_the_parent_and_records_ancestors(self):
        root = self.store.publish("structured", {"definition": self.definition})
        draft = respond({"op": "branch_strategy", "id": root["id"], "strategy_id": "alternative"}, self.root)["draft"]
        self.assertEqual(draft["parent_id"], root["id"])
        self.assertEqual(draft["definition"]["id"], "alternative")
        self.store.save_draft("structured", draft)
        reopened = self.store.load_draft("structured")
        branch = self.store.publish("structured", reopened)
        self.assertEqual(self.store.resolve(branch["id"])["parent_id"], root["id"])
        self.assertEqual(self.store.resolve(root["id"])["definition"]["id"], self.definition["id"])
        self.assertEqual(self.store.publish("structured", {"definition": self.definition}), root)
        lineage = respond({"op": "strategy_lineage", "id": branch["id"]}, self.root)
        self.assertEqual([item["id"] for item in lineage["versions"]], [branch["id"], root["id"]])
        self.assertIsNone(lineage["next"])

    def test_unknown_and_cross_kind_parents_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "missing"):
            self.store.save_draft("structured", {"definition": self.definition, "parent_id": "f" * 64})
        root = self.store.publish("structured", {"definition": self.definition})
        with self.assertRaisesRegex(ValueError, "strategy type"):
            self.store.publish("programmatic", {"manifest": "{}", "source": "", "parent_id": root["id"]})
        with self.assertRaisesRegex(ValueError, "new strategy ID"):
            self.store.branch(root["id"], self.definition["id"])

    def test_programmatic_branch_retains_source_and_can_continue_a_revision(self):
        source = "def on_close(context): return None\n"
        manifest = json.dumps({"schema": 1, "id": "program", "timeframe": "1m", "lookback_bars": 2, "parameters": {}})
        root = self.store.publish("programmatic", {"source": source, "manifest": manifest})
        branch = self.store.branch(root["id"], "program-test")
        self.assertEqual(branch["source"], source)
        result = self.store.publish("programmatic", branch)
        self.assertEqual(self.store.resolve(result["id"])["parent_id"], root["id"])
        self.assertEqual(
            self.store.publish("programmatic", {**branch, "parent_id": result["id"]}),
            result,
        )
