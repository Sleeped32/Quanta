from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from quanta_research.download_worker import run
from quanta_research.market_catalog import DatasetCatalog
from test_market_download import Pages


class WorkerTests(unittest.TestCase):
    @patch("quanta_research.download_worker.BinanceSpotProvider", Pages)
    def test_inclusive_utc_day_and_cancel(self):
        with TemporaryDirectory() as folder:
            control = Path(folder)
            root = control / "market"
            key = run(root, control, "1970-01-01", "1970-01-01", "")
            manifest, _ = DatasetCatalog(root).resolve(key)
            self.assertEqual(manifest["acquisition"]["request"]["end_ms"], 86400000)
            self.assertEqual(manifest["rowCount"], 3)
            (control / "cancel").touch()
            with self.assertRaises(InterruptedError):
                run(root, control, "1970-01-01", "1970-01-02", key)
            self.assertEqual(DatasetCatalog(root).resolve(key)[0], manifest)
