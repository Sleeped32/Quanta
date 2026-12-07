from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from quanta_research.experiment import Experiment, run_experiment
from quanta_research.market_catalog import DatasetCatalog
from quanta_research.market_normalize import normalize_history
from test_market_quality import INSTRUMENT,candle


class ExperimentTests(unittest.TestCase):
    def test_trace_trade_history_metrics_and_repeat(self):
        with TemporaryDirectory() as folder:
            store=DatasetCatalog(Path(folder))
            rows=[dict(candle(i*60000),open=str(o),close=str(c),low="1",high="20")
                  for i,(o,c) in enumerate([(10,10),(10,12),(10,8),(9,9)])]
            key=store.publish(normalize_history(INSTRUMENT,60000,rows),{})
            config=Experiment(key,"100",period=2)
            r=run_experiment(store,config)
            self.assertEqual(r,run_experiment(store,config))
            self.assertEqual([d["reason"] for d in r["decisions"]],
                             ["warmup","strategy_signal","strategy_signal","strategy_signal"])
            self.assertEqual([o["status"] for o in r["orders"]],["filled","filled","cancelled"])
            self.assertEqual([f["order_id"] for f in r["fills"]],[1,2])
            self.assertEqual([m["equity"] for m in r["marks"]],["100","100","80","90"])
            self.assertEqual(r["metrics"],dict(final_equity="90",fills=2,fees="0",net_return=(-1,10),max_drawdown=(1,5)))

    def test_reject_invalid_config(self):
        for fields in [dict(period=0),dict(slippage_bps=10000),dict(stop_bps=-1)]:
            with self.assertRaises(ValueError):
                Experiment("a"*64,"100",**fields)
