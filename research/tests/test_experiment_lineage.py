from contextlib import closing
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest

from quanta_research.backtest_worker import persist_result
from quanta_research.experiment_lineage import read_lineage
from quanta_research.market_catalog import DatasetCatalog
from quanta_research.market_normalize import normalize_history
from test_market_quality import INSTRUMENT, candle


class ExperimentLineageTests(unittest.TestCase):
    def test_saved_job_resolves_original_inputs_group_and_retry(self):
        with TemporaryDirectory() as folder:
            private = Path(folder)
            root = private / "market"
            catalog = DatasetCatalog(root)
            history = normalize_history(INSTRUMENT, 60_000, [candle(0), candle(60_000)])
            original = catalog.publish(history, {"kind": "fixture"})
            child = catalog.publish(history, {"kind": "extension"}, parent=original)
            result_id = persist_result(root / "experiments", {
                "config": {"dataset_id": child}, "engine": "spot-reference-v1",
                "engineSha256": "a" * 64, "candleSha256": "b" * 64,
                "strategyRevision": "close-mean", "policy": "spot-close-v1",
                "version": 1, "metricRegistryVersion": 13,
            })
            config = json.dumps({"dataset_id": child, "strategy": "close-mean", "initial_cash": "100"})
            with closing(sqlite3.connect(private / "catalog.sqlite3")) as db, db:
                db.executescript("""
                    CREATE TABLE experiment_batches
                      (id, kind, space_id, search_seed, search_method);
                    CREATE TABLE experiment_jobs
                      (id, state, config, retry_of, batch_id, result_id, trial_parameters,
                       wall_seconds, address_space_mib, created_at, started_at, finished_at);
                    INSERT INTO experiment_batches VALUES (7, 'random', 'space', 42, NULL);
                """)
                db.executemany("INSERT INTO experiment_jobs VALUES (?,?,?,?,?,?,?,?,?,?,?,?)", [
                    (1, "failed", config, None, 7, None, '{"period":10}', 900, 4096, 10, 11, 12),
                    (2, "complete", config, 1, 7, result_id, '{"period":10}', 900, 4096, 13, 14, 15),
                    (3, "queued", config, None, 7, None, '{"period":20}', 900, 4096, 16, None, None),
                ])
            lineage = read_lineage(root, 2)
            self.assertEqual([node["id"] for node in lineage["datasets"]], [child, original])
            self.assertEqual([job["id"] for job in lineage["ancestors"]], [1])
            self.assertEqual([job["id"] for job in read_lineage(root, 1)["retries"]], [2])
            self.assertEqual(lineage["batch"]["seed"], 42)
            self.assertEqual([job["id"] for job in lineage["batch"]["trials"]], [1, 3])
            self.assertEqual(lineage["trialParameters"], {"period": 10})
            self.assertEqual(lineage["artifact"]["engineSha256"], "a" * 64)
            (root / "experiments" / (result_id + ".json")).write_text("{}")
            stale = read_lineage(root, 2)
            self.assertEqual(stale["artifact"]["status"], "unavailable")
            self.assertEqual(stale["datasets"], lineage["datasets"])
