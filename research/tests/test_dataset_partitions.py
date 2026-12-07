from contextlib import closing
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from quanta_research.dataset_partitions import partition_dataset
from quanta_research.market_catalog import DatasetCatalog
from quanta_research.market_normalize import normalize_history
from quanta_research.market_parquet import CandleFile
from test_market_quality import INSTRUMENT, candle


class DatasetPartitionTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.catalog = DatasetCatalog(Path(folder.name))
        self.parent = self.catalog.publish(normalize_history(INSTRUMENT, 60_000, [
            candle(0), dict(candle(60_000), availableTimeMs=180_000),
            candle(120_000), candle(180_000), candle(240_000), candle(300_000, complete=False),
        ]), {})

    def test_publishes_pinned_nonoverlapping_windows_and_excludes_late_bars(self):
        report = partition_dataset(self.catalog, self.parent, 120_000, 240_000)
        self.assertEqual(report, partition_dataset(self.catalog, self.parent, 120_000, 240_000))
        self.assertEqual(report["parent"], self.parent)
        self.assertEqual(report["validationStartMs"], 120_000)
        self.assertEqual(report["testStartMs"], 240_000)
        windows = report["partitions"]
        self.assertEqual([item["role"] for item in windows], ["train", "validation", "test"])
        self.assertEqual([item["excluded"] for item in windows], [1, 0, 0])
        self.assertEqual([item["rows"] for item in windows], [1, 2, 1])
        self.assertEqual(self.catalog.resolve(self.parent)[0]["rowCount"], 5)
        for window, starts in zip(windows, [[0], [120_000, 180_000], [240_000]], strict=True):
            manifest, path = self.catalog.resolve(window["id"])
            self.assertEqual(manifest["parent"], self.parent)
            self.assertEqual(manifest["acquisition"]["partitionId"], report["partitionId"])
            self.assertEqual(manifest["acquisition"]["role"], window["role"])
            with CandleFile(path) as stored:
                self.assertEqual([row["openTimeMs"] for row in stored.candles()], starts)
        with self.assertRaisesRegex(ValueError, "partition"):
            partition_dataset(self.catalog, windows[1]["id"], 180_000, 240_000)

    def test_invalid_cutoffs_and_failed_publication_leave_no_partial_catalog(self):
        for cutoffs in [(240_000, 120_000), (120_001, 240_000), (120_000, 360_000)]:
            with self.subTest(cutoffs=cutoffs), self.assertRaises(ValueError):
                partition_dataset(self.catalog, self.parent, *cutoffs)

        import os

        real_link = os.link
        links = 0

        def fail_second(source, destination):
            nonlocal links
            links += 1
            if links == 2:
                raise OSError("fixture")
            return real_link(source, destination)

        with patch("quanta_research.market_catalog.os.link", side_effect=fail_second):
            with self.assertRaisesRegex(OSError, "fixture"):
                partition_dataset(self.catalog, self.parent, 120_000, 240_000)
        with closing(sqlite3.connect(self.catalog.database)) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM datasets").fetchone(), (1,))
