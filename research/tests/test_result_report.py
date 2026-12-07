import csv
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from quanta_research.backtest_worker import persist_result
from quanta_research.market_catalog import DatasetCatalog
from quanta_research.market_normalize import normalize_history
from quanta_research.result_report import export_report
from test_market_quality import INSTRUMENT, candle


class ResultReportTests(unittest.TestCase):
    def test_portable_report_preserves_provenance_and_exact_metrics(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            dataset = DatasetCatalog(root).publish(normalize_history(INSTRUMENT, 60000, [candle(0)]), {
                "kind": "synthetic-test", "seed": 42, "privatePath": "/tmp/hidden-source",
            })
            manifest_dataset, _ = DatasetCatalog(root).resolve(dataset)
            result = {
                "version": 1, "metricRegistryVersion": 13, "quoteAsset": "USDT", "policy": "spot-close-v1",
                "config": {"dataset_id": dataset, "initial_cash": "10", "strategy": "structured",
                           "definition": {"source": "PRIVATE_SOURCE"}},
                "candleSha256": manifest_dataset["candleSha256"], "engineSha256": "b" * 64,
                "marks": [{"at_ms": 60000, "equity": "12"}],
                "decisions": [], "orders": [], "fills": [],
                "metrics": {"net_return": [1, 5], "max_drawdown": None, "net_pnl": "2.00000001"},
            }
            key = persist_result(root / "experiments", result)
            paths = export_report(root, key)
            self.assertEqual(export_report(root, key), paths)
            manifest = json.loads(Path(paths["manifest"]).read_text())
            data = Path(paths["metrics"]).read_bytes()
            rows = {row["metric"]: row for row in csv.DictReader(data.decode().splitlines())}
            self.assertEqual(manifest["resultId"], key)
            self.assertEqual(manifest["dataset"]["source"]["kind"], "synthetic-test")
            self.assertEqual(manifest["dataset"]["source"]["seed"], 42)
            self.assertNotIn("privatePath", manifest["dataset"]["source"])
            self.assertNotIn("PRIVATE_SOURCE", json.dumps(manifest))
            self.assertEqual(manifest["files"]["metrics.csv"]["sha256"], sha256(data).hexdigest())
            self.assertEqual((rows["net_return"]["numerator"], rows["net_return"]["denominator"]), ("1", "5"))
            self.assertEqual(rows["net_pnl"]["value"], "2.00000001")
            self.assertEqual(rows["max_drawdown"]["value"], "")
            self.assertEqual(manifest["metrics"]["max_drawdown"], None)
            Path(paths["metrics"]).write_text("local edits")
            with self.assertRaisesRegex(ValueError, "differs"):
                export_report(root, key)
            self.assertEqual(Path(paths["metrics"]).read_text(), "local edits")

    def test_bad_result_does_not_create_an_export(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            key = persist_result(root / "experiments", {})
            (root / "experiments" / f"{key}.json").write_text("corrupt")
            with self.assertRaisesRegex(ValueError, "checksum"):
                export_report(root, key)
            self.assertFalse((root / "reports").exists())
