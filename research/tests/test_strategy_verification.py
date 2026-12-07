from hashlib import sha256
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from quanta_research.isolated_python import ApprovedPython
from quanta_research.structured_strategy import compile_strategy
from quanta_research.strategy_verification import verify_programmatic, verify_structured

FIXTURE = Path(__file__).resolve().parents[2] / "tests/reference/spot-strategy-v1.json"


class StrategyVerificationTests(unittest.TestCase):
    def test_graph_audit_reports_actual_warmup_and_unused_node(self):
        definition = json.loads(FIXTURE.read_text())
        definition["nodes"].append({"id": "unused", "op": "constant", "version": 1, "value": 1})
        result = verify_structured(definition)
        self.assertEqual(result["revision"], compile_strategy(definition).revision)
        self.assertEqual(result["warmup"], {"entry": 7, "exit": 7})
        self.assertEqual(result["node_count"], 10)
        self.assertEqual(result["approval"], "built_in")
        self.assertEqual(result["issues"][0]["nodes"], ["unused"])

    def test_rejects_invalid_graph_before_reporting_readiness(self):
        definition = json.loads(FIXTURE.read_text())
        definition["entry"] = "close"
        with self.assertRaisesRegex(ValueError, "condition"):
            verify_structured(definition)

    def test_programmatic_audit_checks_entry_point_and_reports_approval(self):
        manifest = json.dumps({"schema": 1, "id": "script", "timeframe": "1m", "lookback_bars": 3, "parameters": {}})
        draft = {"manifest": manifest, "source": "def on_close(context): return None\n"}
        result = verify_programmatic(draft)
        self.assertEqual(result["warmup"], {"lookback": 3})
        self.assertEqual(result["approval"], "required")
        with self.assertRaisesRegex(ValueError, "on_close"):
            verify_programmatic({**draft, "source": "def on_close(): return None\n"})

    @unittest.skipUnless(os.environ.get("QUANTA_TEST_ISOLATION") == "1", "opt-in Linux sandbox integration")
    def test_preflight_checks_approval_without_executing_the_authored_source(self):
        source = "raise RuntimeError('authored code should not run')\ndef on_close(context): return None\n"
        manifest = json.dumps({"schema": 1, "id": "verified", "timeframe": "1m", "lookback_bars": 1, "parameters": {}})
        draft = {"source": source, "manifest": manifest}
        with TemporaryDirectory() as folder:
            root = Path(folder)
            worker = ApprovedPython(root)
            self.assertEqual(verify_programmatic(draft, worker)["approval"], "required")
            path = root / "draft.py"
            path.write_text(source)
            identity = worker.approve(path, sha256(source.encode()).hexdigest())
            self.assertEqual(verify_programmatic(draft, worker)["approval"], "approved")
            worker.revoke(identity)
            self.assertEqual(verify_programmatic(draft, worker)["approval"], "required")
