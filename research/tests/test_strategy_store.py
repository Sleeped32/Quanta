from hashlib import sha256
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from quanta_research.backtest_worker import reopen_result, run
from quanta_research.experiment import Experiment
from quanta_research.isolated_python import ApprovedPython
from quanta_research.market_catalog import DatasetCatalog
from quanta_research.market_normalize import normalize_history
from quanta_research.strategy_store import StrategyStore
from quanta_research.studio_bridge import respond

from test_market_quality import INSTRUMENT, candle

FIXTURE = Path(__file__).resolve().parents[2] / "tests/reference/spot-strategy-v1.json"


class StrategyStoreTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.store = StrategyStore(self.root)
        self.structured = {"definition": json.loads(FIXTURE.read_text())}
        self.program = {
            "source": "def on_close(context):\n    return None\n",
            "manifest": json.dumps({"schema": 1, "id": "sample", "timeframe": "1m", "lookback_bars": 2, "parameters": {}}),
        }

    def test_editable_draft_survives_reopen_and_invalid_draft_cannot_publish(self):
        draft = {"definition": {**self.structured["definition"], "entry": "absent"}}
        self.store.save_draft("structured", draft)
        self.assertEqual(StrategyStore(self.root).load_draft("structured"), draft)
        with self.assertRaises(ValueError):
            self.store.publish("structured", draft)
        self.assertEqual(self.store.list_versions(), [])
        self.assertEqual(self.store.load_draft("structured"), draft)

    def test_version_is_immutable_and_reordered_graph_is_reused(self):
        first = self.store.publish("structured", self.structured)
        self.structured["definition"]["nodes"].reverse()
        self.assertEqual(self.store.publish("structured", self.structured), first)
        self.structured["definition"]["allocation"]["quantity_atoms"] += 20
        updated = self.store.publish("structured", self.structured)
        self.assertNotEqual(updated, first)
        self.assertNotEqual(self.store.resolve(first["id"])["definition"], self.store.resolve(updated["id"])["definition"])
        self.assertEqual(len(self.store.list_versions()), 2)

    def test_programmatic_revision_pins_exact_source_and_metadata(self):
        self.store.save_draft("programmatic", self.program)
        first = respond({"op": "publish_strategy", "kind": "programmatic", "draft": self.program}, self.root)
        version = self.store.resolve(first["id"])
        self.assertEqual(version["source"], self.program["source"])
        self.assertEqual(version["definition"]["source_sha256"], sha256(self.program["source"].encode()).hexdigest())
        self.program["source"] += "# updated\n"
        self.assertNotEqual(self.store.publish("programmatic", self.program), first)
        self.assertEqual(self.store.resolve(first["id"])["source"], version["source"])

    def test_published_definition_drives_replay_and_is_pinned_to_results(self):
        first = self.store.publish("structured", self.structured)
        self.store.save_draft("structured", {"definition": {"id": "discarded"}})
        key = DatasetCatalog(self.root).publish(normalize_history(INSTRUMENT, 60000, [candle(0), candle(60000)]), {})
        control = self.root / "control"
        control.mkdir()
        config = Experiment(key, "10", strategy="structured", strategy_revision_id=first["id"])
        result = reopen_result(self.root / "experiments", run(self.root, control, config))
        self.assertEqual(result["config"]["strategy_revision_id"], first["id"])
        self.assertEqual(result["strategyRevision"], first["compiled_revision"])
        with self.assertRaisesRegex(ValueError, "strategy type"):
            run(self.root, control, Experiment(key, "10", strategy="programmatic", strategy_revision_id=first["id"]))

    @unittest.skipUnless(os.environ.get("QUANTA_TEST_ISOLATION") == "1", "opt-in Linux sandbox integration")
    def test_published_python_requires_separate_approval_and_replays_when_approved(self):
        self.program["source"] = "def on_close(context): return {'side': 'buy', 'quantity_atoms': 100000000}\n"
        revision = self.store.publish("programmatic", self.program)
        records = [candle(offset * 60000) for offset in range(3)]
        key = DatasetCatalog(self.root).publish(normalize_history(INSTRUMENT, 60000, records), {})
        control = self.root / "control"
        control.mkdir()
        config = Experiment(key, "10", strategy="programmatic", strategy_revision_id=revision["id"])
        with self.assertRaisesRegex(ValueError, "source approval"):
            run(self.root, control, config)
        source = self.root / "reviewed.py"
        source.write_text(self.program["source"])
        digest = self.store.resolve(revision["id"])["definition"]["source_sha256"]
        ApprovedPython(self.root).approve(source, digest)
        result = reopen_result(self.root / "experiments", run(self.root, control, config))
        self.assertEqual(result["config"]["strategy_revision_id"], revision["id"])
        self.assertEqual(result["fills"][0]["quantity"], "1")
