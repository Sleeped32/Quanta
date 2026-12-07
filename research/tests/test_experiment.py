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
            expected = dict(final_equity="90", fills=2, fees="0", net_return=(-1, 10), max_drawdown=(1, 5),
                            net_pnl="-10", realized_pnl="-10", unrealized_pnl="0", risk_return_count=3)
            self.assertEqual({key: r["metrics"][key] for key in expected}, expected)

    def test_reject_invalid_config(self):
        for fields in [dict(period=0),dict(slippage_bps=10000),dict(stop_bps=-1)]:
            with self.assertRaises(ValueError):
                Experiment("a"*64,"100",**fields)

    def test_independent_whole_atom_ledger_and_passive_benchmark(self):
        from decimal import Decimal
        # Hand ledger: buy 2 units at 10, sell 2 at 9. Passive entry occurs at
        # the second candle open of 5, buying 4 and marking them at final close 9.
        rows = [dict(candle(i*60000),open=str(o),close=str(c),low="1",high="20")
                for i,(o,c) in enumerate([(5,10),(5,12),(10,8),(9,9)])]
        with TemporaryDirectory() as folder:
            store=DatasetCatalog(Path(folder))
            key=store.publish(normalize_history(INSTRUMENT,60000,rows),{})
            result=run_experiment(store,Experiment(key,"20",period=2))
            passive=run_experiment(store,Experiment(key,"20",strategy="buy-hold"))
        self.assertEqual([Decimal(f["gross"]) for f in result["fills"]],[20,18])
        self.assertEqual(result["metrics"]["final_equity"],"18")
        benchmark = result["benchmark"]
        self.assertEqual((benchmark["strategy"], benchmark["equity"], benchmark["fills"]), ("buy-hold", "36", 1))
        self.assertEqual((benchmark["entryOutcome"], benchmark["entryMs"]), ("filled", 60000))
        self.assertEqual(result["metrics"]["benchmark_net_return"], (4, 5))
        self.assertEqual(result["metrics"]["benchmark_max_drawdown"], (1, 3))
        self.assertEqual(result["metrics"]["excess_net_return"], (-9, 10))
        self.assertEqual(result["metrics"]["excess_net_pnl"], "-18")
        self.assertEqual(passive["metrics"]["final_equity"],"36")
        self.assertEqual(passive["metrics"]["excess_net_return"], (0, 1))
        self.assertRegex(result["engineSha256"],r"^[0-9a-f]{64}$")

    def test_cash_benchmark_records_missing_entry_and_zero_return(self):
        with TemporaryDirectory() as folder:
            store = DatasetCatalog(Path(folder))
            key = store.publish(normalize_history(INSTRUMENT, 60000, [candle(0)]), {})
            result = run_experiment(store, Experiment(key, "20", strategy="buy-hold"))
        self.assertEqual(result["benchmark"]["entryOutcome"], "cancelled")
        self.assertEqual(result["benchmark"]["entryReason"], "end_of_data")
        self.assertIsNone(result["benchmark"]["entryMs"])
        self.assertEqual(result["metrics"]["benchmark_net_return"], (0, 1))
