from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from quanta_research.backtest_worker import persist_result
from quanta_research.experiment import Experiment, run_experiment
from quanta_research.market_catalog import DatasetCatalog
from quanta_research.market_normalize import normalize_history
from quanta_research.result_summary import summary

from test_market_quality import INSTRUMENT, candle


class ProfitabilityTests(unittest.TestCase):
    def test_fees_inventory_and_profit_reconcile_to_an_independent_quote_ledger(self):
        prices = (("1", "1"), ("1", "1"), ("2", "2"), ("2", "2"), ("3", "3"), ("3", "4"))
        rows = [dict(candle(n * 60000), open=o, close=c, high=max(o, c), low=min(o, c))
                for n, (o, c) in enumerate(prices)]
        definition = {
            "schema": 1, "id": "profitability", "timeframe": "1m", "entry": "yes", "exit": "yes",
            "allocation": {"quantity_atoms": 100000000}, "nodes": [
                {"id": "price", "op": "close", "version": 1},
                {"id": "yes", "op": "ge", "version": 1, "left": "price", "right": "price"},
            ],
        }
        with TemporaryDirectory() as folder:
            root = Path(folder)
            catalog = DatasetCatalog(root)
            key = catalog.publish(normalize_history(INSTRUMENT, 60000, rows), {})
            result = run_experiment(catalog, Experiment(key, "10", fee_bps=100, strategy="structured", definition=definition))
            result_id = persist_result(root / "experiments", result)
            projection = summary(root, result_id)
        metrics = result["metrics"]
        self.assertEqual(metrics["realized_pnl"], "1.92")
        self.assertEqual(metrics["unrealized_pnl"], "0.97")
        self.assertEqual(metrics["net_pnl"], "2.89")
        self.assertEqual(metrics["fees"], "0.11")
        self.assertEqual(metrics["final_equity"], "12.89")
        self.assertEqual(metrics["net_return"], (289, 1000))
        self.assertEqual(projection["quoteAsset"], "USDT")
        self.assertEqual(projection["metrics"]["net_pnl"], "2.89")

    def test_earlier_saved_results_keep_their_registry_and_available_fields(self):
        result = {
            "metricRegistryVersion": 1, "config": {}, "metrics": {"net_return": [1, 10]},
            "decisions": [], "orders": [], "fills": [],
        }
        with TemporaryDirectory() as folder:
            root = Path(folder)
            projection = summary(root, persist_result(root / "experiments", result))
        self.assertEqual(projection["metrics"], result["metrics"])
        self.assertEqual(projection["metricRegistryVersion"], 1)
        self.assertEqual([entry["key"] for entry in projection["metricDefinitions"]], ["net_return"])
