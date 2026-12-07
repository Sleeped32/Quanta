from hashlib import sha256
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from quanta_research.backtest_worker import reopen_result, run
from quanta_research.experiment import Experiment
from quanta_research.isolated_python import ApprovedPython, STDLIB_SHA256
from quanta_research.market_catalog import DatasetCatalog
from quanta_research.market_normalize import normalize_history

from test_market_quality import INSTRUMENT, candle


class ApprovedPythonTests(unittest.TestCase):
    def setUp(self):
        self.directory = TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.worker = ApprovedPython(self.root)
        self.source = self.root / "authored.py"

    def approve(self, code: str) -> str:
        self.source.write_text(code)
        return self.worker.approve(self.source, sha256(code.encode()).hexdigest())

    def test_approval_is_bound_to_source_and_dependency_bytes(self):
        code = "def on_close(context): return None\n"
        digest = self.approve(code)
        with self.assertRaisesRegex(ValueError, "reviewed identity"):
            self.worker.approve(self.source, "0" * 64)
        original = self.worker.bind(digest, STDLIB_SHA256)
        self.assertEqual(original.text, code)
        with self.assertRaisesRegex(ValueError, "dependency"):
            self.worker.bind(digest, "1" * 64)
        changed = self.approve(code + "# changed\n")
        self.assertNotEqual(changed, digest)
        self.worker.revoke(digest)
        with self.assertRaisesRegex(ValueError, "approval"):
            self.worker.bind(digest, STDLIB_SHA256)
        stored = next((self.root / "python-approvals").iterdir())
        stored.write_text(code)
        with self.assertRaisesRegex(ValueError, "identity"):
            self.worker.bind(changed, STDLIB_SHA256)

    @unittest.skipUnless(os.environ.get("QUANTA_TEST_ISOLATION") == "1", "opt-in Linux sandbox integration")
    def test_synthetic_local_file_network_write_and_process_are_denied(self):
        private = self.root / "private.txt"
        private.write_text("disposable fixture")
        code = f"""
import os
import socket

def on_close(context):
    try:
        open({str(private)!r}).close()
    except OSError:
        pass
    else:
        return False
    for attempt in (lambda: open('/file', 'w'), socket.socket, os.fork):
        try:
            result = attempt()
        except OSError:
            continue
        if hasattr(result, 'close'):
            result.close()
        return False
    return not os.environ and context == {{'test': 7}}
"""
        code_id = self.approve(code)
        self.worker.probe()
        self.assertIs(self.worker.invoke(self.worker.bind(code_id, STDLIB_SHA256), "on_close", {"test": 7}), True)
        self.assertEqual(private.read_text(), "disposable fixture")

    @unittest.skipUnless(os.environ.get("QUANTA_TEST_ISOLATION") == "1", "opt-in Linux sandbox integration")
    def test_experiments_use_approved_code_and_publish_standard_fills(self):
        key = DatasetCatalog(self.root).publish(
            normalize_history(INSTRUMENT, 60000, [candle(index * 60000) for index in range(3)]), {},
        )
        code_id = self.approve(
            "def on_close(context):\n"
            "    if context['portfolio']['quantity'] == '0':\n"
            "        return {'side': 'buy', 'quantity_atoms': 100000000}\n"
        )
        definition = dict(schema=1, id="sample", timeframe="1m", lookback_bars=2,
                          source_sha256=code_id, dependencies_sha256=STDLIB_SHA256, parameters={})
        control = self.root / "control"
        control.mkdir()
        config = Experiment(key, "10", strategy="programmatic", definition=definition)
        result = reopen_result(self.root / "experiments", run(self.root, control, config))
        self.assertEqual([row["reason"] for row in result["decisions"][:2]], ["warmup", "strategy_signal"])
        self.assertEqual(result["fills"][0]["quantity"], "1")
        code_id = self.approve("def evaluate(inputs, parameters): return inputs['price'][-1] == parameters['floor']\n")
        component = dict(id="on-floor", version=1, inputs={"price": "number"}, output="boolean", warmup_bars=2,
                         parameters={"floor": {"min": 0, "max": 300000000, "default": 100000000}},
                         source_sha256=code_id, dependencies_sha256=STDLIB_SHA256)
        definition = dict(schema=1, id="custom-graph", timeframe="1m", allocation={"quantity_atoms": 100000000},
                          python_components=[component], entry="condition", exit="condition",
                          nodes=[{"id": "close", "op": "close", "version": 1},
                                 {"id": "condition", "op": "on-floor", "version": 1, "price": "close", "floor": 100000000}])
        config = Experiment(key, "10", strategy="structured", definition=definition)
        result = reopen_result(self.root / "experiments", run(self.root, control, config))
        self.assertEqual([row["reason"] for row in result["decisions"][:2]], ["warmup", "strategy_signal"])
        self.assertEqual(result["fills"][0]["quantity"], "1")
        self.worker.revoke(code_id)
        with self.assertRaisesRegex(ValueError, "approval"):
            run(self.root, control, config)
        self.assertEqual(len(list((self.root / "experiments").glob("*.json"))), 2)

    @unittest.skipUnless(os.environ.get("QUANTA_TEST_ISOLATION") == "1", "opt-in Linux sandbox integration")
    def test_resource_failure_does_not_disable_following_worker(self):
        for code in (
            "def on_close(context):\n    while True: pass\n",
            "def on_close(context): return 'x' * 9000\n",
        ):
            with self.subTest(code=code):
                digest = self.approve(code)
                with self.assertRaisesRegex(ValueError, "worker failed"):
                    self.worker.invoke(self.worker.bind(digest, STDLIB_SHA256), "on_close", {})
        self.worker.probe()
