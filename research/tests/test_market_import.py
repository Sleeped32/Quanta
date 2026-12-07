from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import pyarrow as pa
import pyarrow.parquet as pq

from quanta_research.market_catalog import DatasetCatalog
from quanta_research.market_import import import_history
from quanta_research.market_parquet import CandleFile
from test_market_quality import INSTRUMENT


class ImportTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.store = DatasetCatalog(self.root / "private")
        self.csv = self.root / "sample.csv"
        self.csv.write_text("open_time,open,high,low,close,volume\n60,1,2,1,2,0.00001\n"
                            "0,1,2,1,2,0.00001\n0,1,2,1,2,0.00001\n")

    def test_formats_and_reopen(self):
        parquet = self.root / "example.parquet"
        pq.write_table(pa.table({"open_time": [60, 0, 0], "open": [1]*3, "high": [2]*3,
                                 "low": [1]*3, "close": [2]*3, "volume": [Decimal(".00001")]*3}),
                       parquet)
        for path in (self.csv, parquet):
            key = import_history(self.store, path, INSTRUMENT, 60000, timestamp_unit="s")
            path.unlink()
            manifest, artifact = self.store.resolve(key)
            with CandleFile(artifact) as source:
                rows = list(source.candles())
            self.assertEqual([r["openTimeMs"] for r in rows], [0, 60000])
            self.assertEqual(rows[-1]["volume"], "0.00001")
            self.assertEqual(rows[0]["sourceSnapshotId"], "sha256:"+manifest["acquisition"]["sourceSha256"])
            self.assertEqual({i["kind"] for i in manifest["quality"]["issues"]},
                             {"duplicate", "out_of_order"})

    def test_reject_malformed_csv_and_lossy_parquet(self):
        for text in ("open_time,open,high,low,close,volume,volume\n",
                     "open_time,open,high,low,close,volume\n0,1,0,1,1,1\n"):
            self.csv.write_text(text)
            with self.assertRaises(ValueError):
                import_history(self.store, self.csv, INSTRUMENT, 60000)
        path = self.root / "float.parquet"
        pq.write_table(pa.table({k:[1.0] for k in ("open_time","open","high","low","close","volume")}), path)
        with self.assertRaises(ValueError):
            import_history(self.store, path, INSTRUMENT, 60000)
        self.assertEqual(list(self.store.objects.iterdir()), [])
