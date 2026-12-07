from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from quanta_research.market_normalize import normalize_history
from quanta_research.market_parquet import CandleFile, write_parquet
from test_market_quality import INSTRUMENT, candle


class ParquetTests(unittest.TestCase):
    def test_multigroup_roundtrip_and_no_overwrite(self):
        with TemporaryDirectory() as root:
            path = Path(root) / "candles.parquet"
            history = normalize_history(INSTRUMENT, 60000, (
                dict(candle(i * 60000), volume="9007199254740993.00000001") for i in range(4100)))
            write_parquet(path, history)
            before = path.read_bytes()
            with self.assertRaises(FileExistsError):
                write_parquet(path, history)
            self.assertEqual(path.read_bytes(), before)
            with CandleFile(path) as source:
                self.assertEqual(source.file.num_row_groups, 2)
                self.assertEqual(source.instrument, INSTRUMENT)
                self.assertEqual(tuple(source.candles()), history.candles)
            self.assertEqual(list(Path(root).iterdir()), [path])

    def test_empty_series_and_failed_write(self):
        with TemporaryDirectory() as root:
            path = Path(root) / "empty.parquet"
            write_parquet(path, normalize_history(INSTRUMENT, 60000, []))
            with CandleFile(path) as source:
                self.assertEqual((source.timeframe_ms, list(source.candles())), (60000, []))
            history = normalize_history(INSTRUMENT, 60000, [candle(0)])
            history.candles[0]["close"] = "bad"
            with self.assertRaises(ValueError):
                write_parquet(Path(root) / "broken.parquet", history)
            self.assertEqual(list(Path(root).iterdir()), [path])
