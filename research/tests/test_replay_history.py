from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from quanta_research.market_catalog import DatasetCatalog
from quanta_research.market_normalize import normalize_history
from quanta_research.replay_history import close_windows, replay_version
from test_market_quality import INSTRUMENT, candle


class HistoryTests(unittest.TestCase):
    def test_delayed_old_bar_cannot_displace_recent_history(self):
        rows = [dict(candle(0), availableTimeMs=200000), candle(60000), candle(120000), candle(300000)]
        with TemporaryDirectory() as folder:
            catalog = DatasetCatalog(Path(folder))
            key = catalog.publish(normalize_history(INSTRUMENT, 60000, rows), {})
            views = list(close_windows(replay_version(catalog, key), 2))
        self.assertEqual([[e.candle["openTimeMs"] for e in h] for _,h in views],
                         [[60000], [60000,120000], [60000,120000], [120000,300000]])
        for e,h in views:
            self.assertTrue(all(x.time_ms <= e.time_ms for x in h))
