from dataclasses import asdict
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import subprocess
import sys
import unittest

from quanta_research.backtest_worker import reopen_result
from quanta_research.experiment import Experiment
from quanta_research.market_catalog import DatasetCatalog
from quanta_research.market_normalize import normalize_history
from test_market_quality import INSTRUMENT,candle


class BacktestWorkerTests(unittest.TestCase):
    def test_fresh_process_repeat_cancel_corrupt(self):
        with TemporaryDirectory() as folder:
            root=Path(folder)
            key=DatasetCatalog(root).publish(normalize_history(INSTRUMENT,60000,[candle(0)]),{})
            args=[sys.executable,"-I","-B","-m","quanta_research.backtest_worker",folder,folder,
                  json.dumps(asdict(Experiment(key,"100")))]
            first=subprocess.check_output(args,text=True).strip()
            self.assertEqual(first,subprocess.check_output(args,text=True).strip())
            result=reopen_result(root/"experiments",first)
            self.assertEqual(result["metrics"]["final_equity"],"100")
            (root/"cancel").touch()
            self.assertEqual(subprocess.run(args).returncode,2)
            self.assertEqual(result,reopen_result(root/"experiments",first))
            (root/"experiments"/(first+".json")).write_bytes(b"oops")
            with self.assertRaisesRegex(ValueError,"checksum"):
                reopen_result(root/"experiments",first)
